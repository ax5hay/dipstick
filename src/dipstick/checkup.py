"""The full check-up: the adapter, every computer, every fault, every reading, and what can be done."""

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Protocol

from dipstick import __version__
from dipstick.adapter_test import Abilities, examine
from dipstick.cars import Profile
from dipstick.computers import Fault, Progress, find, identify, read_faults, role_of
from dipstick.elm import Adapter, AdapterError, Address, NoCar, NoReply
from dipstick.frames import GarbledReply
from dipstick.garage import Pace
from dipstick.monitors import Monitor, TestResult, freeze_frame, readiness, test_results
from dipstick.options import options
from dipstick.pids import BITMAPS, Reading, decode, supported_pids
from dipstick.scan import Scan, run_scan
from dipstick.transports import ConnectionLost

SCHEMA = 2

STEPS = {
    "standard": "What every car must answer",
    "more": "Self-tests and stored snapshots",
    "computers": "Every computer in the car",
    "adapter": "What this adapter can do",
    "idle": "Readings at idle",
    "fast": "Readings at 2,500 rpm",
}


@dataclass(frozen=True)
class Phase:
    """One way the engine is asked to run while its readings are taken."""

    pace: Pace
    request: str
    rpm: tuple[float, float]
    seconds: float = 0
    """How long to let it settle first."""


OFF = Phase("off", "Turn the ignition on, but leave the engine off.", (0, 0))
RUNNING = (
    Phase("idle", "Start the engine and let it idle, in neutral with the handbrake on.", (400, 1500), 3),
    Phase("fast", "Hold the accelerator so the engine stays near 2,500 rpm.", (1800, 3500), 2),
)


class Person(Protocol):
    def ready(self, request: str) -> bool:
        """Ask the person to do something. False if they would rather not."""
        ...


class Driver(Person, Protocol):
    """Does what is asked by itself, to a simulated car."""

    def finished(self) -> None:
        """Nothing more will be asked."""
        ...


@dataclass
class Computer:
    address: Address
    role: str
    identity: dict[str, str] = field(default_factory=dict)
    faults: list[Fault] | None = None
    """None means it did not say, which is not the same as no faults."""
    readings: list[Reading] = field(default_factory=list)


@dataclass
class Checkup:
    taken_at: str
    simulated: bool
    profile: Profile | None
    scan: Scan | None = None
    abilities: Abilities | None = None
    readiness: list[Monitor] = field(default_factory=list)
    tests: list[TestResult] = field(default_factory=list)
    freeze_frame: tuple[str, list[Reading]] | None = None
    freeze_frame_known: bool = False
    """Whether the car said if it has one. Without this, silence would look like "none"."""
    computers: list[Computer] = field(default_factory=list)
    phases: dict[str, list[Reading]] = field(default_factory=dict)
    done: list[str] = field(default_factory=list)
    """Steps that finished. A check-up given back to :func:`run_checkup` carries on after them."""
    missing: list[str] = field(default_factory=list)
    """What was not found out, and why."""
    ended_early: str | None = None

    def to_dict(self) -> dict[str, Any]:
        scan = self.scan.to_dict() if self.scan else None
        if scan:
            del scan["transcript"]  # the check-up's own is far longer, and says nothing the rest does not
        found = {
            "schema": SCHEMA,
            "dipstick": __version__,
            "taken_at": self.taken_at,
            "simulated": self.simulated,
            "ended_early": self.ended_early,
            "missing": self.missing,
            "profile": {"make": self.profile.make, "model": self.profile.model} if self.profile else None,
            "abilities": asdict(self.abilities) if self.abilities else None,
            "standard": scan,
            "readiness": [asdict(monitor) for monitor in self.readiness],
            "tests": [asdict(result) for result in self.tests],
            "freeze_frame": {"code": self.freeze_frame[0], "readings": _dicts(self.freeze_frame[1])}
            if self.freeze_frame
            else None,
            "freeze_frame_known": self.freeze_frame_known,
            "computers": [asdict(computer) for computer in self.computers],
            "phases": {name: _dicts(readings) for name, readings in self.phases.items()},
            "options": [asdict(option) for option in options(self)],
        }
        return found | {"summary": summary(found)}


def run_checkup(
    adapter: Adapter,
    *,
    person: Person,
    profile: Profile | None = None,
    private: bool = False,
    deep: bool = False,
    simulated: bool = False,
    unfinished: Checkup | None = None,
    on_progress: Progress = lambda done, total, label: None,
    wait: Callable[[float], None] = time.sleep,
) -> Checkup:
    """Find out as much as this car will say. Whatever was found out is always returned."""
    checkup = unfinished or Checkup(
        datetime.now().astimezone().isoformat(timespec="seconds"), simulated, profile
    )
    checkup.ended_early = None
    if unfinished:
        adapter.start()
    steps: list[tuple[str, Callable[[], None]]] = [
        ("standard", lambda: _standard(adapter, checkup, person, private, on_progress)),
        ("more", lambda: _more(adapter, checkup, on_progress)),
        ("computers", lambda: _computers(adapter, checkup, private, deep, on_progress)),
        ("adapter", lambda: _adapter(adapter, checkup)),
        *(
            (phase.pace, lambda phase=phase: _phase(adapter, checkup, person, phase, wait))
            for phase in RUNNING
        ),
    ]
    for name, step in steps:
        if name in checkup.done:
            continue
        on_progress(0, 1, STEPS[name])
        try:
            step()
        except (ConnectionLost, NoCar) as error:
            checkup.ended_early = str(error)
            break
        checkup.done.append(name)
    return checkup


def _standard(adapter: Adapter, checkup: Checkup, person: Person, private: bool, progress: Progress) -> None:
    person.ready(OFF.request)
    scan = run_scan(
        adapter,
        simulated=checkup.simulated,
        include_vin=private,
        measure_speed=not checkup.simulated,
        on_progress=progress,
    )
    checkup.scan = scan
    if scan.ended_early:
        raise ConnectionLost(scan.ended_early)
    checkup.missing += scan.notes
    checkup.missing += [
        f"The car did not say whether it has {kind} fault codes."
        for kind, codes in scan.faults.items()
        if codes is None
    ]


def _more(adapter: Adapter, checkup: Checkup, progress: Progress) -> None:
    """Readiness, what a fault was stored with, and the car's own test results."""
    assert checkup.scan
    for ecu in checkup.scan.ecus.values():
        if 0x01 in ecu.raw and not checkup.readiness:
            checkup.readiness = readiness(bytes.fromhex(ecu.raw[0x01]))

    def ask(command: str) -> dict[str, bytes]:
        try:
            replies = adapter.query(command)
            checkup.freeze_frame_known |= command == "020200" and bool(replies)
            return replies
        except NoReply:
            checkup.missing.append(f"No usable answer to {command}.")
            return {}

    checkup.freeze_frame = freeze_frame(ask)
    if adapter.long_addresses is None:
        return  # before CAN these results had another form, which dipstick does not read
    monitors: set[int] = set()
    for base in BITMAPS:
        for payload in ask(f"06{base:02X}").values():
            monitors |= set(supported_pids(base, payload[2:]))
        if base + 0x20 not in monitors:
            break
    wanted = sorted(monitors - set(BITMAPS))
    for number, monitor in enumerate(wanted):
        progress(number, len(wanted), "Reading the car's own test results")
        for payload in ask(f"06{monitor:02X}").values():
            checkup.tests += test_results(payload)


def _computers(adapter: Adapter, checkup: Checkup, private: bool, deep: bool, progress: Progress) -> None:
    profile = checkup.profile
    known = {question.address.request: question.address for question in profile.questions} if profile else {}
    try:
        addresses = find(adapter, known.values(), deep, progress)
    except AdapterError as error:
        checkup.missing.append(f"The other computers were not asked. {error}.")
        return
    if adapter.long_addresses is None:
        checkup.missing.append("Cars this old do not let their computers be asked one by one.")
    kept = {computer.address: computer for computer in checkup.computers}
    for number, address in enumerate(addresses):
        progress(number, len(addresses), "Asking each computer")
        if address in kept:
            continue
        role = (profile.computers.get(address.request, "") if profile else "") or role_of(address)
        computer = Computer(address, role, identify(adapter, address, private))
        try:
            computer.faults = read_faults(adapter, address)
        except GarbledReply:
            checkup.missing.append(f"The fault codes of {_who(computer)} arrived damaged.")
        if profile:
            computer.readings = _own_readings(adapter, address, profile, progress)
        checkup.computers.append(computer)
        if computer.faults is None:
            checkup.missing.append(f"{_who(computer)} did not say whether it has fault codes.")


def _own_readings(adapter: Adapter, address: Address, profile: Profile, progress: Progress) -> list[Reading]:
    readings = []
    questions = [question for question in profile.questions if question.address.request == address.request]
    for number, question in enumerate(questions):
        progress(number, len(questions), "Asking for the maker's own readings")
        try:
            payload = adapter.ask(address, question.command)
        except NoReply:
            continue
        for signal in question.signals if payload else ():
            value = signal.decode(payload[3:]) if payload else None
            if value is not None:
                readings.append(Reading(int(question.command[2:], 16), signal.name, value, signal.unit))
    return readings


def _adapter(adapter: Adapter, checkup: Checkup) -> None:
    engine = next((c.address for c in checkup.computers if c.role == "Engine"), None)
    checkup.abilities = examine(adapter, engine)
    if checkup.scan:
        checkup.abilities.refused = checkup.scan.adapter.refused
        checkup.abilities.reads_per_second = checkup.scan.reads_per_second


def _phase(
    adapter: Adapter, checkup: Checkup, person: Person, phase: Phase, wait: Callable[[float], None]
) -> None:
    assert checkup.scan
    low, high = phase.rpm
    for _ in range(2):
        if not person.ready(phase.request):
            checkup.missing.append(f"Readings with the engine at {phase.pace} were skipped.")
            return
        wait(phase.seconds)
        rpm = _read(adapter, 0x0C)
        if rpm and isinstance(rpm[0].value, float | int) and low <= rpm[0].value <= high:
            break
    else:
        checkup.missing.append(f"The engine was not at {phase.pace} speed, so those readings were not taken.")
        return
    pids = sorted({pid for ecu in checkup.scan.ecus.values() for pid in ecu.supported})
    checkup.phases[phase.pace] = [reading for pid in pids for reading in _read(adapter, pid)]


def _read(adapter: Adapter, pid: int) -> list[Reading]:
    try:
        replies = adapter.query(f"01{pid:02X}")
    except NoReply:
        return []
    return decode(pid, replies[min(replies)][2:]) if replies else []


def _who(computer: Computer) -> str:
    return (
        f"The {computer.role.lower()} computer" if computer.role else f"Computer {computer.address.request}"
    )


def _dicts(readings: list[Reading]) -> list[dict[str, Any]]:
    return [asdict(reading) for reading in readings]


def summary(checkup: dict[str, Any]) -> str:
    """The car in one sentence. Silence is never reported as good news."""
    standard = checkup["standard"]
    if not standard:
        return "The car could not be read."
    engine = {code for codes in standard["faults"].values() for code in codes or ()}
    others = {(c["address"]["request"], f["code"]) for c in checkup["computers"] for f in c["faults"] or ()}
    codes = engine | {code for _, code in others}
    silent = sum(c["faults"] is None for c in checkup["computers"])
    silent += all(codes is None for codes in standard["faults"].values())
    quiet = f" {silent} computer{'s' * (silent != 1)} did not say." if silent else ""
    if codes:
        return (
            f"{len(codes)} fault code{'s' * (len(codes) != 1)} to look at: {', '.join(sorted(codes))}."
            + quiet
        )
    if checkup["ended_early"]:
        return "No fault codes so far, but the check-up is not finished." + quiet
    return "No fault codes in what the car would tell." + quiet
