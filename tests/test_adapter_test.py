"""Finding out what an adapter can do by trying, not by asking."""

from dipstick.adapter_test import examine
from dipstick.elm import Adapter, Address
from dipstick.garage import SimulatedCar
from dipstick.simulator import Loopback, Quirks

ENGINE = Address("7E0", "7E8")


def adapter_on(car, better=False, **quirks):
    adapter = Adapter(Loopback(SimulatedCar(car, Quirks(**quirks), better_adapter=better)))
    adapter.start()
    return adapter


def test_a_low_cost_adapter_cannot_send_long_questions():
    found = examine(adapter_on("petrol"), ENGINE)
    assert (found.chip, found.long_replies, found.long_questions) == ("ELM327", True, False)


def test_a_better_one_can():
    found = examine(adapter_on("petrol", better=True), ENGINE)
    assert (found.chip, found.identity, found.long_questions) == ("STN", "STN2120 v5.8", True)


def test_long_replies_that_never_arrive_whole():
    assert examine(adapter_on("petrol", garbles={"0904": 99}), ENGINE).long_replies is False


def test_an_old_car_settles_nothing():
    found = examine(adapter_on("old"), None)
    assert (found.long_replies, found.long_questions) == (None, None)


def test_a_computer_that_does_not_answer_settles_nothing():
    assert examine(adapter_on("petrol"), Address("7E7", "7EF")).long_questions is None
