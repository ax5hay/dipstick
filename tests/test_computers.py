"""Finding the computers in a car, who they are, and what they complain about."""

import pytest

from dipstick.computers import Fault, find, identify, read_faults, role_of
from dipstick.elm import Address, NoReply
from dipstick.frames import GarbledReply

ENGINE = Address("7E0", "7E8")
TYRES = Address("751", "759")


class Car:
    """Stands in for the adapter: computers by address, and what each says to a question."""

    def __init__(self, computers, long_addresses=False):
        self.computers, self.long_addresses = computers, long_addresses
        self.knocked, self.asked = [], []

    def knock(self, request):
        self.knocked.append(request)
        return [a.reply for a in self.computers if a.request == request]

    def ask(self, address, command):
        self.asked.append(command)
        answer = self.computers[address].get(command)
        if isinstance(answer, Exception):
            raise answer
        return None if answer is None else bytes.fromhex(answer)


def test_finds_the_usual_ones_and_the_ones_a_profile_knows():
    car = Car({ENGINE: {}, TYRES: {}})
    assert find(car, known=[TYRES]) == [TYRES, ENGINE]
    assert len(car.knocked) == 9  # 7E0 to 7E7, and the one that was known


def test_a_deep_search_tries_every_diagnostic_address_once():
    far = Address("7B0", "7B8")
    car = Car({ENGINE: {}, TYRES: {}, far: {}})
    assert find(car, known=[], deep=True) == [TYRES, far, ENGINE]
    assert len(car.knocked) == len(set(car.knocked))
    # An address that replies are sent from is somebody's voice, so nothing is sent there.
    assert not {"759", "7B8", "7DF"} & set(car.knocked)
    assert not {f"7E{n:X}" for n in range(8, 16)} & set(car.knocked)


def test_newer_cars_have_long_addresses():
    engine, brakes = Address("18DA10F1", "18DAF110"), Address("18DA28F1", "18DAF128")
    car = Car({engine: {}, brakes: {}}, long_addresses=True)
    assert find(car, known=[]) == [engine, brakes]
    assert role_of(engine) == "Engine"
    assert role_of(brakes) == "Brakes"


def test_older_cars_have_none_to_find():
    car = Car({}, long_addresses=None)
    assert find(car, known=[]) == []
    assert car.knocked == []


def test_only_agreed_addresses_get_a_role():
    assert role_of(ENGINE) == "Engine"
    assert role_of(TYRES) == ""


def test_identity_is_what_the_computer_says_about_itself():
    car = Car(
        {ENGINE: {"22F187": "62F18741424331200000", "22F18B": "62F18B20230415", "22F189": "62F18901FF"}}
    )
    assert identify(car, ENGINE) == {"Part number": "ABC1", "Software": "01FF", "Made": "2023-04-15"}


def test_the_vin_and_serial_number_are_not_asked_for():
    car = Car({ENGINE: {"22F190": "62F19041", "22F18C": "62F18C41"}})
    identify(car, ENGINE)
    assert not {"22F190", "22F18C"} & set(car.asked)
    assert identify(car, ENGINE, private=True) == {"VIN": "A", "Serial number": "A"}


def test_one_answer_that_never_arrives_does_not_lose_the_rest():
    car = Car({ENGINE: {"22F187": NoReply("no"), "22F189": "62F18941"}})
    assert identify(car, ENGINE) == {"Software": "A"}


def test_fault_codes_with_their_state():
    car = Car({TYRES: {"19028D": "59028D" + "01331309" + "C1000088" + "51620004"}})
    assert read_faults(car, TYRES) == [
        Fault("P0133", "13", "now", False),
        Fault("U0100", "00", "stored", True),
        Fault("C1162", "00", "pending", False),
    ]


def test_not_tested_yet_is_not_a_fault():
    car = Car({TYRES: {"19028D": "5902FF" + "01330050"}})
    assert read_faults(car, TYRES) == []


def test_no_faults_and_no_answer_are_different():
    assert read_faults(Car({TYRES: {"19028D": "59028D"}}), TYRES) == []
    assert read_faults(Car({TYRES: {}}), TYRES) is None
    assert read_faults(Car({TYRES: {"19028D": NoReply("no")}}), TYRES) is None


def test_half_a_fault_code_is_damage():
    with pytest.raises(GarbledReply):
        read_faults(Car({TYRES: {"19028D": "59028D0133"}}), TYRES)
