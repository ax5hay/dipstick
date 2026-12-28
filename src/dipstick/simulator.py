"""A made-up diesel car behind a made-up ELM327, for trying things without a car.

The numbers are typical of a small turbo diesel idling when warm. They were not recorded from any
real vehicle.
"""

import time
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field

from dipstick.pids import BITMAPS
from dipstick.transports import ConnectionLost, TransportTimeout

VIN = "SIMULATEDCAR00001"  # not a possible VIN: real ones never contain the letter I

CLONE_REFUSES = frozenset({"AT@1", "ATAT1", "ATIGN", "ATPPS"})
"""Commands that cheap copies of the chip commonly do not know."""

_ENGINE = {
    0x04: "38", 0x05: "7B", 0x0B: "65", 0x0C: "0C80", 0x0D: "00", 0x0F: "4B", 0x10: "0320",
    0x1C: "20", 0x1F: "0258", 0x21: "0000", 0x23: "0BB8", 0x2C: "40", 0x2D: "80", 0x2F: "9E",
    0x30: "2A", 0x31: "0C35", 0x33: "62", 0x42: "3714", 0x46: "46", 0x49: "00", 0x4A: "00",
    0x51: "04", 0x5C: "82", 0x5D: "6A00", 0x5E: "000E", 0x61: "7D", 0x62: "87", 0x63: "0104",
    0x78: "03" + "0898" + "0802" + "0000" + "0000",
    0x7A: "01" + "0012" + "0000" + "0000",
}  # fmt: skip
_SECOND = {0x0D: "00"}


@dataclass
class Quirks:
    """Ways for the simulated adapter or car to be difficult."""

    refuses: Collection[str] = frozenset()
    """Commands answered with a question mark."""
    unsupported: Collection[str] = frozenset()
    """Questions the car has no answer to."""
    garbles: Mapping[str, int] = field(default_factory=dict)
    """How many times the reply to a command arrives damaged."""
    silent: Mapping[str, int] = field(default_factory=dict)
    """How many times the reply to a command never arrives."""
    late: Collection[str] = frozenset()
    """Commands whose reply turns up only after the next command was sent."""
    drops_after: int | None = None
    """The link dies after this many commands."""
    ignition: bool = True
    protocol: str = "6"
    stored: Collection[str] = ()
    pending: Collection[str] = ()
    latency: float = 0.0


class SimulatedElm:
    def __init__(self, quirks: Quirks | None = None) -> None:
        self.quirks = quirks or Quirks()
        self.received: list[str] = []
        self._garbles = dict(self.quirks.garbles)
        self._silent = dict(self.quirks.silent)
        status = bytes([0x80 * bool(self.quirks.stored) | len(self.quirks.stored), 0x07, 0x65, 0x00])
        long = self.quirks.protocol in "79"
        self.ecus: dict[str, dict[int, bytes]] = {
            "18DAF110" if long else "7E8": _with_maps(_ENGINE, status),
            "18DAF118" if long else "7E9": _with_maps(_SECOND, bytes(4)),
        }

    def reply(self, command: str) -> str | None:
        """What the adapter prints, up to its prompt. None if it stays silent."""
        self.received.append(command)
        if self.quirks.drops_after is not None and len(self.received) > self.quirks.drops_after:
            raise ConnectionLost("the simulated adapter dropped the connection")
        if self._silent.get(command, 0) > 0:
            self._silent[command] -= 1
            return None
        if command in self.quirks.refuses:
            lines = ["?"]
        elif command.startswith(("AT", "ST")):
            lines = [self._setting(command)]
        elif not self.quirks.ignition:
            lines = ["SEARCHING...", "UNABLE TO CONNECT"]
        else:
            lines = self._ask_car(command) or ["NO DATA"]
        if self._garbles.get(command, 0) > 0:
            self._garbles[command] -= 1
            lines = [lines[0][:-3], *lines[1:]]
        return "\r".join(lines) + "\r\r>"

    def _setting(self, command: str) -> str:
        if command.startswith("ST"):
            return "?"  # only the better adapters know these
        return {
            "ATZ": "ELM327 v1.5",
            "ATI": "ELM327 v1.5",
            "AT@1": "OBDII to RS232 Interpreter",
            "ATRV": "14.1V",
            "ATIGN": "ON",
            "ATDPN": f"A{self.quirks.protocol}",
            "ATPPS": "00:FF F  01:FF F",
        }.get(command, "OK")

    def _ask_car(self, command: str) -> list[str]:
        if command in self.quirks.unsupported:
            return []
        service, pid = int(command[:2], 16), int(command[2:] or "0", 16)
        lines = []
        for number, (ecu, pids) in enumerate(self.ecus.items()):
            data = self._answer(service, pid, pids, engine=number == 0)
            if data is not None:
                head = bytes([service + 0x40]) + (bytes([pid]) if command[2:] else b"")
                lines += _frames(ecu, head + data)
        return lines

    def _answer(self, service: int, pid: int, pids: dict[int, bytes], engine: bool) -> bytes | None:
        if service == 0x01:
            return pids.get(pid)
        if service == 0x09:
            texts = {
                0x02: VIN.encode(),
                0x04: b"SIM-CAL-0001".ljust(16, b"\0"),
                0x0A: b"ECM\0-EngineControl\0\0",
            }
            if not engine:
                return None
            if pid == 0:
                return _map(0, texts)
            return b"\x01" + texts[pid] if pid in texts else None
        codes = {0x03: self.quirks.stored, 0x07: self.quirks.pending}.get(service, ()) if engine else ()
        return bytes([len(codes)]) + b"".join(_fault(code) for code in codes)


class Loopback:
    """Connects straight to a simulated adapter, with no port in between and no real waiting."""

    name = "simulator"

    def __init__(self, elm: SimulatedElm) -> None:
        self.elm = elm
        self._buffer = b""
        self._held_back = b""

    def write(self, data: bytes) -> None:
        command = data.decode("ascii").strip()
        time.sleep(self.elm.quirks.latency)
        reply = (self.elm.reply(command) or "").encode("ascii")
        self._buffer += self._held_back
        self._held_back = b""
        if command in self.elm.quirks.late:
            self._held_back = reply
        else:
            self._buffer += reply

    def read_until(self, end: bytes, timeout: float) -> bytes:
        reply, found, rest = self._buffer.partition(end)
        if not found:
            raise TransportTimeout
        self._buffer = rest
        return reply + found

    def discard(self) -> None:
        self._buffer = b""

    def close(self) -> None:
        pass


def _with_maps(values: Mapping[int, str], status: bytes) -> dict[int, bytes]:
    """Add the monitor status, and the maps that say which PIDs are supported."""
    pids = {0x01: status} | {pid: bytes.fromhex(data) for pid, data in values.items()}
    last = max(pids)
    pages = [base for base in BITMAPS if base <= last]
    return pids | {base: _map(base, [*pids, *pages]) for base in pages}


def _map(base: int, pids: Collection[int]) -> bytes:
    return sum(1 << (32 - (pid - base)) for pid in set(pids) if 0 < pid - base <= 32).to_bytes(4)


def _fault(code: str) -> bytes:
    return ("PCBU".index(code[0]) << 14 | int(code[1:], 16)).to_bytes(2)


def _frames(ecu: str, payload: bytes) -> list[str]:
    """Split a payload into CAN frames, padded the way cars pad them."""
    if len(payload) <= 7:
        return [ecu + f"{len(payload):02X}" + payload.ljust(7, b"\xaa").hex().upper()]
    frames = [ecu + f"1{len(payload):03X}" + payload[:6].hex().upper()]
    for number, start in enumerate(range(6, len(payload), 7), start=1):
        chunk = payload[start : start + 7].ljust(7, b"\xaa")
        frames.append(ecu + f"2{number % 16:X}" + chunk.hex().upper())
    return frames
