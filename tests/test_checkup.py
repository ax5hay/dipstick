"""The full check-up, from start to finish, on four simulated cars."""

import json

import pytest

from dipstick.checkup import OFF, RUNNING, run_checkup
from dipstick.elm import Adapter
from dipstick.garage import SimulatedCar
from dipstick.safety import check
from dipstick.simulator import Loopback, Quirks


class Driver:
    """Does what it is asked to the simulated car, except what it was told to refuse."""

    def __init__(self, car, refuses=()):
        self.car, self.refuses, self.asked = car, refuses, []

    def ready(self, request):
        self.asked.append(request)
        [name] = [phase.pace for phase in (OFF, *RUNNING) if phase.request == request]
        if name in self.refuses:
            return False
        self.car.pace = name
        return True


def checked(name, better=False, refuses=(), unfinished=None, **options):
    quirks = options.pop("quirks", {})
    car = SimulatedCar(name, Quirks(**quirks), better_adapter=better)
    driver = Driver(car, refuses)
    result = run_checkup(
        Adapter(Loopback(car)),
        person=driver,
        simulated=True,
        unfinished=unfinished,
        wait=lambda seconds: None,
        **options,
    )
    return result, car, driver


@pytest.mark.parametrize("name", ["diesel", "petrol", "modern", "old"])
def test_every_car_is_read_from_start_to_finish(name):
    result, _, driver = checked(name)
    assert result.ended_early is None
    assert result.done == ["standard", "more", "computers", "adapter", "idle", "fast"]
    assert driver.asked == [OFF.request, *(phase.request for phase in RUNNING)]
    rpm = {
        name: next(r.value for r in found if r.name == "Engine speed")
        for name, found in result.phases.items()
    }
    assert rpm == {"idle": 750, "fast": 2500}
    json.dumps(result.to_dict())


@pytest.mark.parametrize("name", ["diesel", "petrol", "modern", "old"])
def test_nothing_is_sent_that_is_not_on_the_reading_list(name):
    _, car, _ = checked(name, better=True, deep=True)
    assert car.received
    for command in car.received:
        assert check(command) == command


def test_a_petrol_car_with_several_computers():
    result, _, _ = checked("petrol", deep=True)
    found = {computer.address.request: computer for computer in result.computers}
    assert list(found) == ["710", "751", "7B0", "7E0", "7E1"]
    assert found["710"].identity["Part number"] == "SIM-GATEWAY-2"  # a long reply from an unusual address
    assert [fault.code for fault in found["751"].faults] == ["C1162"]
    assert found["710"].faults == []
    assert found["7B0"].faults is None
    assert "Computer 7B0 did not say whether it has fault codes." in result.missing
    assert result.scan.faults["stored"] == ["P0171"]
    assert result.freeze_frame[0] == "P0171"
    assert result.readiness
    assert result.tests


def test_an_old_car_gives_its_codes_and_says_what_it_cannot_do():
    result, _, _ = checked("old")
    assert result.scan.faults["stored"] == ["P0133", "P0171", "P0300", "P0420"]
    assert result.scan.faults["permanent"] is None
    assert result.computers == []
    assert any("one by one" in note for note in result.missing)


def test_the_vin_is_not_asked_for():
    _, car, _ = checked("petrol", deep=True)
    assert not {"0902", "22F190", "22F18C"} & set(car.received)


def test_declining_to_start_the_engine_only_loses_those_readings():
    result, _, _ = checked("petrol", refuses=("idle", "fast"))
    assert result.phases == {}
    assert result.ended_early is None
    assert sum("skipped" in note for note in result.missing) == 2


def test_an_engine_that_is_not_doing_what_was_asked_is_not_recorded_as_if_it_was():
    car = SimulatedCar("petrol")

    class Forgetful:
        def ready(self, request):
            return True  # but never starts it

    result = run_checkup(Adapter(Loopback(car)), person=Forgetful(), simulated=True, wait=lambda s: None)
    assert result.phases == {}
    assert any("was not at idle speed" in note for note in result.missing)


@pytest.mark.parametrize("after", [5, 20, 60, 90, 120])
def test_a_lost_link_keeps_what_was_found_and_can_carry_on(after):
    broken, _, _ = checked("petrol", quirks={"drops_after": after})
    assert broken.ended_early
    json.dumps(broken.to_dict())
    before = list(broken.done)
    whole, _, _ = checked("petrol", unfinished=broken)
    assert whole.ended_early is None
    assert whole.done[: len(before)] == before
    assert len(whole.done) == 6
    addresses = [computer.address for computer in whole.computers]
    assert len(addresses) == len(set(addresses))


def test_options_say_why():
    result, _, _ = checked("petrol", deep=True)
    options = {option["title"]: option for option in result.to_dict()["options"]}
    assert options["Live engine readings"]["group"] == "ready"
    assert options["Fault codes from every computer"]["why"] == "4 of 5 computers gave theirs. 1 did not say."
    injectors = options["Code new injectors"]
    assert injectors["group"] == "not here"
    assert "later version" in injectors["why"]
    assert "adapter cannot send" in injectors["why"]


def test_only_a_diesel_is_offered_diesel_work():
    def titles(name):
        return {option["title"] for option in checked(name)[0].to_dict()["options"]}

    assert "Clean the soot filter" in titles("diesel")
    assert "Clean the soot filter" not in titles("petrol")
    assert "Clean the soot filter" in titles("old")  # it does not say what it burns


def test_a_better_adapter_removes_that_reason():
    result, _, _ = checked("petrol", better=True)
    [injectors] = [o for o in result.to_dict()["options"] if o["title"] == "Code new injectors"]
    assert "adapter" not in injectors["why"]


def snapshot_reason(result):
    title = "What the engine was doing when a fault was stored"
    [option] = [o for o in result.to_dict()["options"] if o["title"] == title]
    return option["why"]


def test_no_snapshot_and_no_answer_about_one_are_different():
    silent, _, _ = checked("modern")
    assert snapshot_reason(silent) == "The car did not say."
    empty, _, _ = checked("diesel")
    assert snapshot_reason(empty) == "Nothing is stored."
