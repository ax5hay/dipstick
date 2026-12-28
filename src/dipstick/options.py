"""What can be done on this car, with this adapter, now. Worked out from what answered, never from a list
of models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from dipstick.checkup import Checkup

type Mode = Literal["Look", "Care", "Mechanic"]
type Group = Literal["ready", "untested", "not here"]

LATER = "Comes in a later version."


@dataclass(frozen=True)
class Option:
    title: str
    mode: Mode
    group: Group
    why: str


@dataclass(frozen=True)
class _Job:
    """Something that changes the car. None of these exist yet, so each says what else it would need."""

    title: str
    mode: Mode
    role: str = ""
    """The computer that does it. Empty if any might."""
    long_questions: bool = False
    diesel: bool = False


_JOBS = (
    _Job("Clear engine fault codes", "Care"),
    _Job("Clear fault codes in the other computers", "Care"),
    _Job("Clear brake, airbag and steering fault codes", "Mechanic", "Brakes"),
    _Job("Oil and service reset", "Care", "Instruments"),
    _Job("Register a new battery", "Care", long_questions=True),
    _Job("Tyre pressure reset", "Care", "Tyres"),
    _Job("Test parts: fans, pumps, injectors, lamps, windows", "Mechanic"),
    _Job("Clean the soot filter", "Mechanic", "Engine", diesel=True),
    _Job("Reset exhaust fluid, EGR and turbo learning", "Mechanic", "Engine", diesel=True),
    _Job("Code new injectors", "Mechanic", "Engine", long_questions=True),
    _Job("Throttle and gearbox learning", "Mechanic", "Gearbox"),
    _Job("Cylinder balance", "Mechanic", "Engine"),
    _Job("Parking brake service position", "Mechanic", "Brakes"),
    _Job("Bleed the ABS", "Mechanic", "Brakes"),
    _Job("Steering angle calibration", "Mechanic", "Steering"),
    _Job("Suspension height and headlamp calibration", "Mechanic"),
    _Job("Code a new airbag computer", "Mechanic", "Airbags", long_questions=True),
    _Job("Coding and hidden features", "Mechanic", long_questions=True),
    _Job("Add keys and remotes", "Mechanic", "Body", long_questions=True),
    _Job("Save and write engine software", "Mechanic", "Engine", long_questions=True),
)


def options(checkup: Checkup) -> list[Option]:
    ecus = checkup.scan.ecus.values() if checkup.scan else ()
    fuels = {reading.value for ecu in ecus for reading in ecu.readings if reading.name == "Fuel type"}
    diesel = not fuels or "Diesel" in fuels  # a car that does not say might be one
    return [*_reading(checkup), *(_job(job, checkup) for job in _JOBS if diesel or not job.diesel)]


def _reading(checkup: Checkup) -> list[Option]:
    def look(title: str, count: int, found: str, missing: str) -> Option:
        return Option(title, "Look", "ready" if count else "not here", found if count else missing)

    engine = (
        [reading for ecu in checkup.scan.ecus.values() for reading in ecu.readings] if checkup.scan else []
    )
    codes = [
        kind for kind, found in (checkup.scan.faults if checkup.scan else {}).items() if found is not None
    ]
    others = [computer for computer in checkup.computers if computer.faults is not None]
    own = [reading for computer in checkup.computers for reading in computer.readings]
    silent = len(checkup.computers) - len(others)
    finished = sum(monitor.ready for monitor in checkup.readiness)
    return [
        look("Live engine readings", len(engine), f"{len(engine)} readings answered.", "None answered."),
        look("Engine fault codes", len(codes), f"Read: {', '.join(codes)}.", "The car did not say."),
        look(
            "Fault codes from every computer",
            len(others),
            f"{len(others)} of {len(checkup.computers)} computers gave theirs."
            + (f" {silent} did not say." if silent else ""),
            "No computer answered on its own."
            if not checkup.computers
            else f"{silent} answered, but none would list its codes.",
        ),
        look(
            "The maker's own readings",
            len(own),
            f"{len(own)} answered.",
            "None answered." if checkup.profile else "No profile was chosen for this car.",
        ),
        look(
            "Is it ready for an emissions test?",
            len(checkup.readiness),
            f"{finished} of {len(checkup.readiness)} self-tests are done.",
            "The car did not say.",
        ),
        look(
            "Results of the car's own tests",
            len(checkup.tests),
            f"{len(checkup.tests)} result{'s' * (len(checkup.tests) != 1)}.",
            "None answered.",
        ),
        look(
            "What the engine was doing when a fault was stored",
            checkup.freeze_frame is not None,
            f"Kept with {checkup.freeze_frame[0]}." if checkup.freeze_frame else "",
            "Nothing is stored." if checkup.freeze_frame_known else "The car did not say.",
        ),
    ]


def _job(job: _Job, checkup: Checkup) -> Option:
    why = [LATER]
    if job.role and not any(computer.role == job.role for computer in checkup.computers):
        why.append(f"dipstick has not found which computer looks after this: {job.role.lower()}.")
    if job.long_questions and checkup.abilities and checkup.abilities.long_questions is False:
        why.append("This adapter cannot send the long messages it needs.")
    return Option(job.title, job.mode, "not here", " ".join(why))
