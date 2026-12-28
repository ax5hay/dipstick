"""One full look at the car: what it can tell us, and what it says right now."""

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from dipstick import __version__
from dipstick.elm import Adapter, AdapterInfo, NoCar, NoReply
from dipstick.pids import BITMAPS, Reading, decode, decode_faults, supported_pids
from dipstick.transports import ConnectionLost

SCHEMA = 1
FAULT_SERVICES = {"stored": "03", "pending": "07", "permanent": "0A"}
SPEED_TEST_SECONDS = 2.0

type Progress = Callable[[int, int, str], None]


@dataclass
class Ecu:
    supported: list[int] = field(default_factory=list)
    readings: list[Reading] = field(default_factory=list)
    raw: dict[int, str] = field(default_factory=dict)
    calibration: str | None = None
    name: str | None = None

    @property
    def undecoded(self) -> dict[int, str]:
        """Answers this version has no formula for."""
        decoded = {reading.pid for reading in self.readings}
        return {pid: data for pid, data in self.raw.items() if pid not in decoded}


@dataclass
class Scan:
    taken_at: str
    simulated: bool
    adapter: AdapterInfo
    transcript: list[tuple[str, list[str]]]
    ecus: dict[str, Ecu] = field(default_factory=dict)
    faults: dict[str, list[str] | None] = field(default_factory=lambda: dict.fromkeys(FAULT_SERVICES))
    """Codes of each kind. None means the car did not say, which is not the same as no faults."""
    vin: str | None = None
    reads_per_second: float | None = None
    notes: list[str] = field(default_factory=list)
    ended_early: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "dipstick": __version__,
            "taken_at": self.taken_at,
            "simulated": self.simulated,
            "ended_early": self.ended_early,
            "adapter": asdict(self.adapter) | {"reads_per_second": self.reads_per_second},
            "vin": self.vin,
            "faults": self.faults,
            "ecus": {address: _ecu_dict(ecu) for address, ecu in self.ecus.items()},
            "notes": self.notes,
            "transcript": self.transcript,
        }


def run_scan(
    adapter: Adapter,
    *,
    simulated: bool = False,
    include_vin: bool = False,
    measure_speed: bool = False,
    on_progress: Progress = lambda done, total, label: None,
) -> Scan:
    """Read everything standard. Once the car has answered, whatever was read is always returned."""
    on_progress(0, 1, "Finding the car")
    scan = Scan(
        taken_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        simulated=simulated,
        adapter=adapter.start(),
        transcript=adapter.transcript,
    )
    try:
        _read(adapter, scan, include_vin, measure_speed, on_progress)
    except (ConnectionLost, NoCar) as error:
        scan.ended_early = str(error)
    return scan


def _read(adapter: Adapter, scan: Scan, include_vin: bool, measure_speed: bool, progress: Progress) -> None:
    def ask(command: str) -> dict[str, bytes]:
        try:
            return adapter.query(command)
        except NoReply as error:
            scan.notes.append(f"No usable answer to {error}")
            return {}

    def ecu(address: str) -> Ecu:
        return scan.ecus.setdefault(address, Ecu())

    for base in BITMAPS:
        for address, payload in ask(f"01{base:02X}").items():
            ecu(address).supported += supported_pids(base, payload[2:])
        if not any(base + 0x20 in e.supported for e in scan.ecus.values()):
            break
    for e in scan.ecus.values():
        e.supported = [pid for pid in e.supported if pid not in BITMAPS]

    pids = sorted({pid for e in scan.ecus.values() for pid in e.supported})
    details = ["0904", "090A"] + ["0902"] * include_vin
    total = len(pids) + len(FAULT_SERVICES) + len(details) + measure_speed
    done = 0

    def step(label: str) -> None:
        nonlocal done
        done += 1
        progress(done, total, label)

    for pid in pids:
        for address, payload in ask(f"01{pid:02X}").items():
            ecu(address).raw[pid] = payload[2:].hex().upper()
            ecu(address).readings += decode(pid, payload[2:])
        step("Reading the engine")

    for kind, service in FAULT_SERVICES.items():
        if replies := ask(service):
            scan.faults[kind] = sorted({code for p in replies.values() for code in decode_faults(p[1:])})
        step("Reading fault codes")

    for command in details:
        for address, payload in ask(command).items():
            text = " ".join(payload[3:].decode("ascii", "replace").replace("\0", " ").split())
            if command == "0902":
                scan.vin = text
            elif command == "0904":
                ecu(address).calibration = text
            else:
                ecu(address).name = text
        step("Reading who is who")

    if measure_speed:
        scan.reads_per_second = _measure_speed(ask)
        step("Timing the adapter")


def _measure_speed(ask: Callable[[str], dict[str, bytes]]) -> float:
    started = time.perf_counter()
    reads = 0
    while (elapsed := time.perf_counter() - started) < SPEED_TEST_SECONDS and reads < 40:
        ask("010C")
        reads += 1
    return round(reads / elapsed, 1)


def _ecu_dict(ecu: Ecu) -> dict[str, Any]:
    return {
        "name": ecu.name,
        "calibration": ecu.calibration,
        "supported": [f"{pid:02X}" for pid in ecu.supported],
        "readings": [
            {"pid": f"{r.pid:02X}", "name": r.name, "value": r.value, "unit": r.unit, "raw": ecu.raw[r.pid]}
            for r in ecu.readings
        ],
        "undecoded": {f"{pid:02X}": data for pid, data in ecu.undecoded.items()},
    }
