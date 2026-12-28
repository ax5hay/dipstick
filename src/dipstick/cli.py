"""The command line."""

import argparse
import json
import sys
import threading
import time
import webbrowser
from datetime import datetime
from io import TextIOWrapper
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.progress import BarColumn, Progress, TaskID, TextColumn

from dipstick import __version__, cars, checkup
from dipstick.discover import Candidate, looks_like_adapter, search
from dipstick.elm import Adapter, AdapterError
from dipstick.garage import CARS, DemoDriver, LiveCar, SimulatedCar
from dipstick.live import Live, serve
from dipstick.report import OIL, render, render_checkup
from dipstick.saved import find_recordings, save
from dipstick.scan import SCHEMA, Scan, run_scan
from dipstick.simulator import Loopback, Quirks, SimulatedElm
from dipstick.transports import ConnectionLost, Transport, TransportTimeout, open_transport

DEMO_LATENCY = 0.02  # seconds per reply, so the demo moves at about the pace of a real adapter

NOTHING_FOUND = """\
No adapter found.

  1. Plug it into the car and turn the ignition on.
  2. Pair it in your Bluetooth settings. It is often called OBDII, with PIN 1234 or 0000.
  3. Run `dipstick find` again.

A Bluetooth LE adapter does not need pairing, but this terminal needs permission to use Bluetooth."""


class _Problem(Exception):
    """Something to tell the person, without a traceback."""


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, TextIOWrapper):  # Windows would use an old character set for a file or a pipe
            stream.reconfigure(encoding="utf-8")
    args = _parser().parse_args(argv)
    try:
        args.run(args)
    except (_Problem, AdapterError, ConnectionLost, TransportTimeout) as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dipstick", description="Reads your car, and says what it found.")
    parser.add_argument("--version", action="version", version=f"dipstick {__version__}")
    commands = parser.add_subparsers(required=True, metavar="command")

    find = commands.add_parser("find", help="look for an adapter")
    find.add_argument("--seconds", type=float, default=6, help="how long to listen for Bluetooth LE")
    find.set_defaults(run=_find)

    scan = commands.add_parser("scan", help="read everything the car offers, once")
    scan.add_argument("--port", help="the adapter to use, as `dipstick find` shows it")
    scan.add_argument("--baud", type=int, default=38400, help="speed of a USB adapter (default 38400)")
    scan.add_argument("--vin", action="store_true", help="also read the VIN, which identifies your car")
    scan.add_argument("--demo", action="store_true", help="scan a simulated car")
    scan.add_argument("--out", type=Path, help="folder to save in (default: scans; a demo is not saved)")
    scan.set_defaults(run=_scan)

    full = commands.add_parser("checkup", help="check the whole car, and see what can be done on it")
    full.add_argument("--port", help="the adapter to use, as `dipstick find` shows it")
    full.add_argument("--baud", type=int, default=38400, help="speed of a USB adapter (default 38400)")
    full.add_argument("--make", help="also ask for this maker's own readings; `--make list` shows them all")
    full.add_argument("--model", help="the model, if its maker has more than one set of readings")
    full.add_argument("--year", type=int, help="the model year")
    full.add_argument(
        "--deep", action="store_true", help="look for computers at every address; a minute or two"
    )
    full.add_argument("--vin", action="store_true", help="also read the VIN and serial numbers")
    full.add_argument("--demo", nargs="?", const="petrol", choices=list(CARS), help="check a simulated car")
    full.add_argument("--out", type=Path, help="folder to save in (default: scans; a demo is not saved)")
    full.set_defaults(run=_checkup)

    live = commands.add_parser("live", help="watch the car on a page in your browser")
    live.add_argument("--port", help="the adapter to use, as `dipstick find` shows it")
    live.add_argument("--baud", type=int, default=38400, help="speed of a USB adapter (default 38400)")
    live.add_argument("--demo", nargs="?", const="diesel", choices=CARS, help="watch a simulated car")
    live.add_argument("--web-port", type=int, default=8327)
    live.add_argument("--no-open", action="store_true", help="do not open the browser")
    live.set_defaults(run=_live)

    replay = commands.add_parser("replay", help="watch past recordings, without the car")
    replay.add_argument("--web-port", type=int, default=8327)
    replay.add_argument("--no-open", action="store_true", help="do not open the browser")
    replay.set_defaults(run=_replay)

    show = commands.add_parser("show", help="show a saved scan again")
    show.add_argument("file", type=Path)
    show.set_defaults(run=_show)
    return parser


def _find(args: argparse.Namespace) -> None:
    candidates = search(args.seconds)
    if not candidates:
        raise _Problem(NOTHING_FOUND)
    for candidate in candidates:
        print(_line(candidate))


def _scan(args: argparse.Namespace) -> None:
    if args.demo:
        transport: Any = Loopback(SimulatedElm(Quirks(latency=DEMO_LATENCY)))
    else:
        transport = open_transport(args.port or _only_adapter(), args.baud)
    try:
        scan = _with_progress(Adapter(transport), args)
    finally:
        transport.close()
    folder = args.out or (None if args.demo else Path("scans"))
    saved = save(scan, folder) if folder else None  # before printing, so nothing can lose it
    Console().print(render(scan.to_dict()))
    if saved:
        print(f"\nSaved to {saved}")


class _AtTheKeyboard:
    """Asks the person at this terminal."""

    def ready(self, request: str) -> bool:
        try:
            return (
                input(f"\n{request}\nPress Enter when it is done, or type s to skip: ").strip().lower() != "s"
            )
        except EOFError:  # nobody is there
            return False


def _checkup(args: argparse.Namespace) -> None:
    if args.make == "list":
        print("\n".join(f"{make}: {', '.join(cars.models(make)) or 'all models'}" for make in cars.makes()))
        return
    profile = _profile(args)
    person: checkup.Person
    if args.demo:
        car = SimulatedCar(args.demo, Quirks(latency=DEMO_LATENCY / 4))
        person, address = DemoDriver(car), ""
    else:
        person, address = _AtTheKeyboard(), args.port or _only_adapter()

    def connect() -> Transport:
        return Loopback(car) if args.demo else open_transport(address, args.baud)

    result: checkup.Checkup | None = None
    while True:
        transport = connect()
        try:
            with _bar() as progress:
                task = progress.add_task("Starting")

                def show(done: int, total: int, label: str, task: TaskID = task) -> None:
                    progress.update(task, completed=done, total=total, description=label)

                result = checkup.run_checkup(
                    Adapter(transport),
                    person=_Aside(person, progress),
                    profile=profile,
                    private=args.vin,
                    deep=args.deep,
                    simulated=bool(args.demo),
                    unfinished=result,
                    on_progress=show,
                    wait=(lambda seconds: None) if args.demo else time.sleep,
                )
        finally:
            transport.close()
        if not result.ended_early or args.demo:
            break
        if not person.ready(f"{result.ended_early}\nEverything so far is kept. Reconnect to carry on."):
            break
    folder = args.out or (None if args.demo else Path("scans"))
    saved = save(result, folder, "checkup-") if folder else None
    Console().print(render_checkup(result.to_dict()))
    if saved:
        print(f"\nSaved to {saved}")


class _Aside:
    """Puts the progress bar away while the person is asked something."""

    def __init__(self, person: checkup.Person, progress: Progress) -> None:
        self._person, self._progress = person, progress

    def ready(self, request: str) -> bool:
        self._progress.stop()
        try:
            return self._person.ready(request)
        finally:
            self._progress.start()


def _profile(args: argparse.Namespace) -> cars.Profile | None:
    if not args.make:
        return None
    try:
        return cars.load(args.make, args.model, args.year)
    except (KeyError, ValueError, OSError) as error:
        raise _Problem(
            f"dipstick has no readings for that car: {error}. "
            "`dipstick checkup --make list` shows what it has, and everything standard works without this."
        ) from error


def _live(args: argparse.Namespace) -> None:
    record = folder = driver = None
    if args.demo:
        car = LiveCar(args.demo, Quirks(latency=DEMO_LATENCY))
        driver = DemoDriver(car, after=2)

        def connect() -> Adapter:
            return Adapter(Loopback(car))
    else:
        address = args.port or _only_adapter()
        folder = Path("scans")
        folder.mkdir(exist_ok=True)
        record = folder / f"live-{datetime.now():%Y-%m-%dT%H%M%S}.jsonl"

        def connect() -> Adapter:
            return Adapter(open_transport(address, args.baud))

    live = Live(connect, simulated=bool(args.demo), record=record, folder=folder, driver=driver)
    reader = threading.Thread(target=live.run)
    reader.start()
    if record:
        print(f"Recording to {record}")
    try:
        _open_page(live, args)
    finally:
        live.stop()
        reader.join(timeout=15)


def _replay(args: argparse.Namespace) -> None:
    if not find_recordings(Path("scans")):
        raise _Problem("There are no recordings in scans/ yet. `dipstick live` makes one each time it runs.")
    _open_page(Live(lambda: Adapter(Loopback(SimulatedElm()))), args)  # never run, so it stays off


def _open_page(live: Live, args: argparse.Namespace) -> None:
    try:
        server = serve(live, args.web_port)
    except OSError as error:
        raise _Problem(
            f"Port {args.web_port} is in use, perhaps by another dipstick page. "
            "Close it, or add --web-port 8400."
        ) from error
    url = f"http://127.0.0.1:{server.server_address[1]}"
    print(f"Open {url}. Press Ctrl-C to stop.", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    finally:
        server.server_close()


def _show(args: argparse.Namespace) -> None:
    try:
        scan = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise _Problem(f"Could not read {args.file}: {error}") from error
    schema = scan.get("schema") if isinstance(scan, dict) else None
    if schema not in (SCHEMA, checkup.SCHEMA):
        raise _Problem(f"{args.file} is not a dipstick scan this version can read")
    Console().print(render(scan) if schema == SCHEMA else render_checkup(scan))


def _only_adapter() -> str:
    candidates = search(6)
    if not candidates:
        raise _Problem(NOTHING_FOUND)
    if len(candidates) > 1 or not looks_like_adapter(candidates[0].name):
        choices = "\n".join(f"  dipstick scan --port {c.address}    ({c.name}, {c.kind})" for c in candidates)
        raise _Problem(f"Not sure which one is your adapter. Choose it yourself:\n\n{choices}")
    return candidates[0].address


def _bar() -> Progress:
    columns = (TextColumn("{task.description}"), BarColumn(complete_style=OIL, finished_style=OIL))
    return Progress(*columns, console=Console(stderr=True), transient=True)


def _with_progress(adapter: Adapter, args: argparse.Namespace) -> Scan:
    with _bar() as progress:
        task = progress.add_task("Starting")
        return run_scan(
            adapter,
            simulated=args.demo,
            include_vin=args.vin,
            measure_speed=not args.demo,
            on_progress=lambda done, total, label: progress.update(
                task, completed=done, total=total, description=label
            ),
        )


def _line(candidate: Candidate) -> str:
    return f"{candidate.name}  ({candidate.kind})\n  dipstick scan --port {candidate.address}"


if __name__ == "__main__":
    sys.exit(main())
