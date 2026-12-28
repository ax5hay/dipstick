"""The live view: read the car over and over, and show it on a page served to this computer only."""

import json
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from typing import Any, TextIO

from dipstick import cars
from dipstick.checkup import Checkup, Driver
from dipstick.elm import Adapter, AdapterError, NoReply
from dipstick.guided import GuidedCheckup
from dipstick.pids import BITMAPS, decode, decode_faults, supported_pids
from dipstick.saved import find_checkups, find_recordings, save
from dipstick.scan import FAULT_SERVICES
from dipstick.transports import ConnectionLost

WEB = Path(__file__).parent / "web"
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".woff2": "font/woff2",
    ".jsonl": "application/x-ndjson",
    ".json": "application/json",
}

# An adapter manages a handful of reads a second, so what moves fast is asked for most often.
FAST = (0x0C, 0x0B, 0x5E, 0x62)
ONCE = {0x1C, 0x51, 0x30, 0x21, 0x4D, 0x63}
FAULTS_EVERY = 60.0
HISTORY = 3000


class Live:
    def __init__(
        self,
        connect: Callable[[], Adapter],
        *,
        simulated: bool = False,
        record: Path | None = None,
        folder: Path | None = None,
        retry_after: float = 2.0,
        driver: Driver | None = None,
        hold: float = 1.5,
    ) -> None:
        self._connect = connect
        self._record = record
        self._retry_after = retry_after
        self._changed = threading.Condition()
        self._stop = threading.Event()
        self._version = 0
        self._history: dict[str, deque[tuple[float, float]]] = defaultdict(lambda: deque(maxlen=HISTORY))
        self._state: dict[str, Any] = {
            "status": "off",  # until run() is called; a replay never calls it
            "message": "",
            "simulated": simulated,
            "adapter": None,
            "readings": {},
            "faults": dict.fromkeys(FAULT_SERVICES),
            "reads_per_second": None,
            "checkup": None,
        }

        def keep(checkup: Checkup) -> None:
            if folder:
                save(checkup, folder, "checkup-")

        self.checkup = GuidedCheckup(
            lambda state: self._update(checkup=state),
            self._stop.is_set,
            simulated=simulated,
            save=keep,
            driver=driver,
            hold=hold,
        )

    def run(self) -> None:
        """Read until stopped, connecting again whenever the link is lost."""
        file = self._record.open("a", encoding="utf-8") if self._record else None
        try:
            while not self._stop.is_set():
                adapter = None
                try:
                    adapter = self._connect()
                    self._read(adapter, file)
                except (ConnectionLost, AdapterError) as error:
                    self._update(status="reconnecting", message=str(error))
                finally:
                    if adapter:
                        adapter.transport.close()
                self._stop.wait(self._retry_after)
        finally:
            if file:
                file.close()

    def stop(self) -> None:
        self._stop.set()
        with self._changed:
            self._changed.notify_all()

    def snapshot(self) -> dict[str, Any]:
        with self._changed:
            return self._copy() | {"history": {name: list(rows) for name, rows in self._history.items()}}

    def wait_for(self, condition: Callable[[dict[str, Any]], object], seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition(self.snapshot()):
                return True
            time.sleep(0.01)
        return False

    def next_change(self, seen: int, timeout: float) -> tuple[int, dict[str, Any]]:
        """Wait for something newer than version ``seen``."""
        with self._changed:
            self._changed.wait_for(lambda: self._version != seen or self._stop.is_set(), timeout)
            return self._version, self._copy()

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def _copy(self) -> dict[str, Any]:
        return self._state | {"readings": dict(self._state["readings"]), "now": time.time()}

    def _update(self, **changes: Any) -> None:
        with self._changed:
            self._state |= changes
            self._version += 1
            self._changed.notify_all()

    def _read(self, adapter: Adapter, file: TextIO | None) -> None:
        self._update(status="connecting", message="")
        info = adapter.start()
        pids = self._supported(adapter)
        self._update(status="live", adapter={"identity": info.identity, "protocol": info.protocol})
        fast = [pid for pid in FAST if pid in pids]
        slow = [pid for pid in pids if pid not in FAST and pid not in ONCE]
        for pid in [pid for pid in pids if pid in ONCE]:
            self._ask(adapter, pid, file)
        faults_due, turn = 0.0, 0
        recent: deque[float] = deque(maxlen=30)
        freshened = 0.0

        def keep_reading() -> float | None:
            """The fast readings, about once a second, or the engine speed alone in between."""
            nonlocal freshened
            if time.monotonic() - freshened > 1:
                for pid in fast:
                    self._ask(adapter, pid, file)
                freshened = time.monotonic()
            elif 0x0C in fast and self._state["checkup"]["status"] == "asking":
                self._ask(adapter, 0x0C, file)
            speed = self._state["readings"].get("Engine speed")
            return float(speed["value"]) if speed else None

        while not self._stop.is_set():
            if self.checkup.wanted:
                self.checkup.run(adapter, keep_reading)
                faults_due = 0.0
            if time.monotonic() >= faults_due:
                self._read_faults(adapter, file)
                faults_due = time.monotonic() + FAULTS_EVERY
            # Everything once as soon as possible, then the fast ones between the slow ones.
            batch = slow if turn == 0 else [*fast, slow[turn % len(slow)]] if slow else fast
            for pid in [*fast, *batch] if turn == 0 else batch:
                if self._stop.is_set() or self.checkup.wanted:
                    break
                self._ask(adapter, pid, file)
                recent.append(time.monotonic())
            turn += 1
            if len(recent) > 1 and recent[-1] > recent[0]:
                self._update(reads_per_second=round((len(recent) - 1) / (recent[-1] - recent[0]), 1))
            adapter.transcript.clear()  # a scan keeps it; hours of this would only fill memory

    @staticmethod
    def _supported(adapter: Adapter) -> list[int]:
        found: set[int] = set()
        for base in BITMAPS:
            for payload in adapter.query(f"01{base:02X}").values():
                found |= set(supported_pids(base, payload[2:]))
            if base + 0x20 not in found:
                break
        # Only what can be decoded: a full-size answer of zeroes shows whether there is a formula.
        return sorted(pid for pid in found if pid not in BITMAPS and decode(pid, b"\x0f" + bytes(12)))

    def _ask(self, adapter: Adapter, pid: int, file: TextIO | None) -> None:
        try:
            replies = adapter.query(f"01{pid:02X}")
        except NoReply:
            return
        if not replies:
            return
        payload = replies[min(replies)]  # the engine's computer has the lowest address
        now = round(time.time(), 2)
        with self._changed:
            for reading in decode(pid, payload[2:]):
                self._state["readings"][reading.name] = {
                    "value": reading.value,
                    "unit": reading.unit,
                    "at": now,
                }
                if not isinstance(reading.value, str):
                    self._history[reading.name].append((now, reading.value))
                if file:
                    file.write(
                        json.dumps([now, reading.name, reading.value, reading.unit], ensure_ascii=False)
                        + "\n"
                    )
            self._version += 1
            self._changed.notify_all()
        if file:
            file.flush()

    def _read_faults(self, adapter: Adapter, file: TextIO | None) -> None:
        faults: dict[str, list[str] | None] = {}
        for kind, service in FAULT_SERVICES.items():
            try:
                replies = adapter.query(service)
            except NoReply:
                replies = {}
            codes = {code for payload in replies.values() for code in decode_faults(payload[1:])}
            faults[kind] = sorted(codes) if replies else None
        self._update(faults=faults)
        if file and None not in faults.values():  # a gap in the recording means it was not known
            found = sorted({code for kind in faults.values() for code in kind or ()})
            file.write(json.dumps([round(time.time(), 2), "Fault codes", ", ".join(found), ""]) + "\n")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # a browser asks for every file of the page at once

    def server_bind(self) -> None:
        # The standard one looks up this computer's name, which can take many seconds on a Mac.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]


def serve(live: Live, port: int, recordings: Path = Path("scans")) -> ThreadingHTTPServer:
    """A server for the page and past recordings, reachable from this computer only."""
    # Only files listed here can be asked for, so no path can lead anywhere else.
    files = {f"/{path.relative_to(WEB).as_posix()}": path for path in WEB.rglob("*") if path.suffix in TYPES}
    files["/"] = WEB / "index.html"

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not self._from_here():
                self.send_error(HTTPStatus.FORBIDDEN)
            elif self.path == "/events":
                self._stream()
            elif self.path == "/recordings":
                self._send(json.dumps(find_recordings(recordings)).encode(), "application/json")
            elif self.path == "/makes":
                self._send(
                    json.dumps({make: cars.models(make) for make in cars.makes()}).encode(), TYPES[".json"]
                )
            elif self.path == "/checkups":
                self._send(json.dumps(find_checkups(recordings)).encode(), TYPES[".json"])
            elif self.path == "/checkup" and live.checkup.result:
                self._send(json.dumps(live.checkup.result).encode(), TYPES[".json"])
            elif (name := self.path.removeprefix("/checkups/")) in find_checkups(recordings):
                self._send((recordings / name).read_bytes(), TYPES[".json"])
            elif self.path in files:
                self._send(files[self.path].read_bytes(), TYPES[files[self.path].suffix])
            elif (name := self.path.removeprefix("/recordings/")) in find_recordings(recordings):
                self._send((recordings / name).read_bytes(), TYPES[".jsonl"])
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            # The header is one another website cannot add without this server's permission.
            if not self._from_here() or self.headers.get("X-Dipstick") != "1":
                self.send_error(HTTPStatus.FORBIDDEN)
            elif self.path != "/checkup":
                self.send_error(HTTPStatus.NOT_FOUND)
            else:
                self.send_response(self._command())
                self.send_header("Content-Length", "0")
                self.end_headers()

        def _command(self) -> HTTPStatus:
            """Start, skip or stop a check-up. Nothing here can change the car."""
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 4096)))
                match body["do"]:
                    case "start":
                        make, year = body.get("make"), int(body.get("year") or 0) or None
                        profile = cars.load(make, body.get("model") or None, year) if make else None
                        if not live.checkup.start(profile, deep=bool(body.get("deep"))):
                            return HTTPStatus.CONFLICT
                    case "skip":
                        live.checkup.skip()
                    case "stop":
                        live.checkup.stop()
                    case _:
                        return HTTPStatus.BAD_REQUEST
            except (ValueError, KeyError, TypeError, OSError, AttributeError):
                return HTTPStatus.BAD_REQUEST
            return HTTPStatus.ACCEPTED

        def _from_here(self) -> bool:
            """Refuse other names, so a website cannot point its own name at this port and read the car."""
            return (self.headers.get("Host") or "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost")

        def _send(self, body: bytes, kind: str) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _stream(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            state, seen = live.snapshot(), -1  # the first message carries the history too
            try:
                while not live.stopped:
                    self.wfile.write(b"data: " + json.dumps(state).encode() + b"\n\n")
                    self.wfile.flush()
                    seen, state = live.next_change(seen, timeout=5)
            except OSError:
                return  # the page was closed

        def log_message(self, format: str, *args: object) -> None:
            pass

    return _Server(("127.0.0.1", port), Handler)
