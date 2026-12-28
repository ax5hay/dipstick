"""Made-up cars for trying a check-up without one. None of the numbers come from a real vehicle."""

import math
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal

from dipstick.elm import Address
from dipstick.simulator import Quirks, SimulatedElm, _fault, _frames, _map, _with_maps

type Pace = Literal["off", "idle", "fast"]

_PETROL = {
    0x04: "4C", 0x05: "7D", 0x06: "82", 0x07: "88", 0x0B: "23", 0x0C: "0BB8", 0x0D: "00", 0x0E: "94",
    0x0F: "46", 0x10: "0118", 0x11: "26", 0x1C: "06", 0x1F: "0258", 0x21: "0000", 0x2F: "80", 0x30: "12",
    0x31: "01F4", 0x33: "64", 0x42: "3714", 0x46: "46", 0x51: "01", 0x5C: "7D",
}  # fmt: skip


@dataclass(frozen=True)
class Module:
    """One computer: what it answers to each question put to it alone."""

    answers: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Car:
    protocol: str
    pids: Mapping[int, str]
    modules: Mapping[Address, Module]
    stored: tuple[str, ...] = ()
    frame: Mapping[int, str] = field(default_factory=dict)
    """What the engine was doing when the first fault was stored."""
    tests: Mapping[int, str] = field(default_factory=dict)
    """Results of the car's own tests, by monitor."""


def _named(part: str, software: str, faults: str = "", **more: str) -> Module:
    return Module(
        {
            "22F186": "62F18601",
            "22F187": "62F187" + part.encode().hex(),
            "22F189": "62F189" + software.encode().hex(),
            "19028D": "59028D" + faults,
        }
        | more
    )


CARS = {
    "diesel": Car(
        protocol="6",
        pids={},
        modules={
            Address("7E0", "7E8"): _named("SIM-ENGINE-01", "0107"),
            Address("7E1", "7E9"): _named("SIM-GEARBOX-1", "0031"),
        },
    ),
    "petrol": Car(
        protocol="6",
        pids=_PETROL,
        modules={
            Address("7E0", "7E8"): _named("SIM-ENGINE-02", "0220", "01710009"),
            Address("7E1", "7E9"): _named("SIM-GEARBOX-2", "0044"),
            Address("710", "77A"): _named("SIM-GATEWAY-2", "0009"),
            Address("751", "759"): _named("SIM-TYRES-2", "0003", "51620004" + "51630050"),
            Address("7B0", "7B8"): Module({"22F186": "7F2233"}),  # says no to everything
        },
        stored=("P0171",),
        frame={0x05: "7B", 0x0C: "1F40", 0x0D: "32"},
        tests={0x01: "01010A0BB00BB00BB0"},
    ),
    "modern": Car(
        protocol="7",
        pids=_PETROL,
        modules={
            Address("18DA10F1", "18DAF110"): _named("SIM-ENGINE-03", "1.4.2"),
            Address("18DA28F1", "18DAF128"): _named("SIM-BRAKES-3", "2.0"),
            Address("18DA40F1", "18DAF140"): _named("SIM-BODY-3", "7.1"),
        },
    ),
    "old": Car(
        protocol="3",
        pids={
            pid: _PETROL[pid] for pid in (0x04, 0x05, 0x06, 0x07, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x11, 0x1C)
        },
        modules={},
        stored=("P0133", "P0171", "P0300", "P0420"),
    ),
}


class SimulatedCar(SimulatedElm):
    """A whole car behind an adapter. ``pace`` is what its engine is doing."""

    def __init__(self, car: str, quirks: Quirks | None = None, better_adapter: bool = False) -> None:
        self.car = CARS[car]
        quirks = quirks or Quirks()
        quirks.protocol, quirks.stored = self.car.protocol, self.car.stored
        super().__init__(quirks)
        self.better_adapter = better_adapter
        self.pace: Pace | None = "off"
        engine = next(iter(self.ecus))
        if self.car.pids:
            status = bytes([0x80 * bool(self.car.stored) | len(self.car.stored), 0x07, 0xE5, 0x20])
            self.ecus = {engine: _with_maps(self.car.pids, status)}
        self._ask_all()

    def _ask_all(self) -> None:
        self._request, self._hears, self._go_on = "", "", ""

    def reply(self, command: str) -> str | None:
        engine = self.ecus[next(iter(self.ecus))]
        self._move(engine)
        return super().reply(command)

    def _move(self, engine: dict[int, bytes]) -> None:
        engine[0x0C] = {"off": 0, "idle": 750 * 4, "fast": 2500 * 4}[self.pace or "idle"].to_bytes(2)

    def _setting(self, command: str) -> str:
        if command == "ATZ":
            self._ask_all()
        elif command in ("ATSH7DF", "ATSHDB33F1"):
            self._request = ""
        elif command.startswith("ATSH"):
            self._request = "18" * command.startswith("ATSHDA") + command[4:]
        elif command.startswith("ATCRA"):
            self._hears = command[5:]
        elif command == "ATFCSM0":
            self._go_on = ""
        elif command.startswith("ATFCSH"):
            self._go_on = command[6:]
        elif command == "STI":
            return "STN2120 v5.8" if self.better_adapter else "?"
        return super()._setting(command)

    def _ask_car(self, command: str) -> list[str]:
        if len(command) > 14 and not self.better_adapter:
            return ["?"]  # an ELM327 does not split a long question
        if self._request:
            return self._ask_one(command)
        service, item = command[:2], int(command[2:4] or "0", 16)
        engine = next(iter(self.ecus))
        extra: bytes | None = None
        if service == "02" and not self.car.frame and command == "020200" and not self.car.pids:
            extra = bytes([0x42, 0x02, 0, 0, 0])  # asked, and nothing is stored
        elif service == "02" and self.car.frame:
            codes = {0x00: _map(0, [0x02, *self.car.frame]), 0x02: _fault(self.car.stored[0])}
            data = codes.get(item) or bytes.fromhex(self.car.frame.get(item, ""))
            extra = bytes([0x42, item, 0]) + data if data else None
        elif service == "06" and self.car.tests:
            data = _map(0, self.car.tests) if item == 0 else bytes.fromhex(self.car.tests.get(item, ""))
            extra = b"\x46" + (b"\0" if item == 0 else b"") + data if data else None
        elif service in ("01", "03", "07", "09", "0A") and self.car.protocol in "6789":
            return super()._ask_car(command)
        elif service in ("01", "03", "07", "0A"):
            return self._ask_old(command, item)
        return _frames(engine, extra) if extra else []

    def _ask_one(self, command: str) -> list[str]:
        found = [(a, m) for a, m in self.car.modules.items() if a.request == self._request]
        if not found:
            return []
        [(address, module)] = found
        if self._hears:
            heard = all(
                wanted in ("X", digit) for wanted, digit in zip(self._hears, address.reply, strict=True)
            )
        else:  # left alone, an adapter hears only the addresses every car uses
            heard = address.reply.startswith(("7E", "18DAF1"))
        if not heard:
            return []
        parts = (
            [command] if len(command) <= 6 else [command[:2] + command[i : i + 4] for i in range(2, 18, 4)]
        )
        said = [module.answers.get(part, "") for part in parts]
        if not any(said):
            refusal = module.answers.get("22F186", "")
            reason = refusal[-2:] if refusal.startswith("7F") else "31"
            return _frames(address.reply, bytes.fromhex(f"7F{command[:2]}{reason}"))
        if said[0].startswith("7F"):
            return _frames(address.reply, bytes.fromhex(said[0]))
        joined = "".join(answer if n == 0 else answer[2:] for n, answer in enumerate(said))
        lines = _frames(address.reply, bytes.fromhex(joined))
        eight_apart = self.car.protocol in "79" or int(address.reply, 16) == int(address.request, 16) + 8
        return lines if eight_apart or self._go_on == address.request else lines[:1]

    def _ask_old(self, command: str, item: int) -> list[str]:
        """A car from before CAN sends lines with their own heads and check bytes, and no counts."""
        pids = next(iter(self.ecus.values()))
        if command.startswith("01"):
            data = self._answer(0x01, item, pids, engine=True)
            payloads = [bytes([0x41, item]) + data] if data else []
        elif command == "0A":
            payloads = []  # permanent codes came with later cars
        else:
            codes = b"".join(_fault(code) for code in (self.car.stored if command == "03" else ()))
            head = bytes([int(command, 16) + 0x40])
            payloads = [head + codes[i : i + 6].ljust(6, b"\0") for i in range(0, max(len(codes), 1), 6)]
        lines = [b"\x48\x6b\x10" + payload for payload in payloads]
        return [(line + bytes([sum(line) & 0xFF])).hex().upper() for line in lines]


class LiveCar(SimulatedCar):
    """The same car started from cold. With no ``pace`` set, someone touches the accelerator now and then."""

    def __init__(
        self, car: str, quirks: Quirks | None = None, clock: Callable[[], float] = time.monotonic
    ) -> None:
        super().__init__(car, quirks)
        self.pace = None
        self._clock = clock
        self._started = self._last = clock()
        self._push = 0.0

    def _move(self, engine: dict[int, bytes]) -> None:
        now = self._clock()
        t, passed, self._last = now - self._started, now - self._last, now
        wanted = max(0.0, math.sin(t / 5)) ** 6 if self.pace is None else 1.0 * (self.pace == "fast")
        self._push += (wanted - self._push) * (1 - math.exp(-passed / 0.4))
        push, warm = self._push, 1 - math.exp(-t / 150)
        rpm = 0.0 if self.pace == "off" else 950 - 130 * warm + 1600 * push + 8 * math.sin(t * 2.1)
        moving = {
            0x04: bytes([int(60 + 90 * push)]),
            0x05: bytes([int(56 + 72 * warm)]),
            0x0B: bytes([int(100 + 70 * push)]) if 0x78 in engine else bytes([int(35 + 50 * push)]),
            0x0C: int(rpm * 4).to_bytes(2),
            0x11: bytes([int(36 + 60 * push)]),
            0x1F: int(t % 65536).to_bytes(2),
            0x23: int(2650 + 6000 * push).to_bytes(2),
            0x5C: bytes([int(56 + 76 * (1 - math.exp(-t / 220)))]),
            0x5E: int(18 + 90 * push).to_bytes(2) if rpm else bytes(2),
            0x61: bytes([int(136 + 52 * push)]),
            0x62: bytes([int(137 + 50 * push)]),
            0x78: b"\x03"
            + int(560 + 1700 * warm + 500 * push).to_bytes(2)
            + int(560 + 1500 * warm).to_bytes(2)
            + bytes(4),
        }
        engine |= {pid: value for pid, value in moving.items() if pid in engine}


class DemoDriver:
    """Does to the simulated car what a person would do to a real one, ``after`` some seconds."""

    def __init__(self, car: SimulatedCar, after: float = 0) -> None:
        self._car, self._after = car, after

    def ready(self, request: str) -> bool:
        pace: Pace = "off" if "engine off" in request else "fast" if "accelerator" in request else "idle"
        if self._after:
            timer = threading.Timer(self._after, setattr, (self._car, "pace", pace))
            timer.daemon = True
            timer.start()
        else:
            self._car.pace = pace
        return True

    def finished(self) -> None:
        if isinstance(self._car, LiveCar):
            self._car.pace = None
