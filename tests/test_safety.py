"""The promise: nothing that could change the car can leave this program."""

import pytest

from dipstick.safety import ForbiddenCommand, check


@pytest.mark.parametrize("command", ["0100", "010C", "0178", "0902", "090A", "03", "07", "0A"])
def test_allows_services_that_only_read(command):
    assert check(command) == command


@pytest.mark.parametrize(
    "command", ["ATZ", "ATE0", "ATH1", "ATSP0", "ATSP6", "ATDPN", "ATRV", "ATI", "ATIGN"]
)
def test_allows_adapter_setup(command):
    assert check(command) == command


@pytest.mark.parametrize(
    "command",
    [
        "020C00",  # the engine speed when a fault was stored
        "0600",  # results of the car's own tests
        "22F187",  # UDS: read one item
        "22F187F189F191F195",  # UDS: read several
        "19028D",  # UDS: fault codes from one computer
        "190401330001",  # UDS: what one fault was stored with
    ],
)
def test_allows_reading_from_every_computer(command):
    assert check(command) == command


@pytest.mark.parametrize(
    "command",
    [
        *("ATSH7DF", "ATSH7E0", "ATSH751", "ATSHDA10F1", "ATSHDB33F1", "ATCP18", "ATCRA7E8", "ATCRA7XX"),
        *("ATCRA18DAF1XX", "ATCRA", "ATAR", "ATSTFF", "ATFCSH7E0", "ATFCSD300000", "ATFCSM1", "ATFCSM0"),
        *("STI", "STDI"),
    ],
)
def test_allows_choosing_which_computer_to_ask(command):
    assert check(command) == command


@pytest.mark.parametrize(
    "command",
    ["ATSH0C0", "ATSH100", "ATSH6F1", "ATSHDB33F2", "ATSHDA10F2", "ATSH00F110", "ATCP00", "ATFCSH0C0"],
)
def test_refuses_addresses_cars_use_among_themselves(command):
    """A header is an address on the car's network. Outside the diagnostic ones, cars listen for commands."""
    with pytest.raises(ForbiddenCommand):
        check(command)


def test_normalises_case_and_spaces():
    assert check(" at sp 0 ") == "ATSP0"
    assert check("01 0c") == "010C"


@pytest.mark.parametrize(
    "command",
    [
        "04",  # clear fault codes
        "0400",
        "08",  # control on-board systems
        "0801",
        "1003",  # UDS: change session
        "1101",  # UDS: reset an ECU
        "14FFFFFF",  # UDS: clear faults
        "2701",  # UDS: security access
        "2EF19000",  # UDS: write data
        "2F010203",  # UDS: actuate
        "31010203",  # UDS: run a routine
        "3400",  # UDS: download
        "3E00",
    ],
)
def test_refuses_services_that_can_change_the_car(command):
    with pytest.raises(ForbiddenCommand):
        check(command)


@pytest.mark.parametrize(
    "command",
    [
        "ATPP0CSV23",  # rewrites the adapter's stored settings
        "ATCAF0",  # hand-built frames, which this list could not read
        "ATMA",  # monitor all: floods a slow adapter
        "ATBRD23",
        "STPX",
    ],
)
def test_refuses_adapter_commands_that_are_not_on_the_list(command):
    with pytest.raises(ForbiddenCommand):
        check(command)


@pytest.mark.parametrize(
    "command",
    ["", " ", "010C\r04", "010C\n04", "0100;04", "01", "hello", "010C04", "22F1", "22F18", "1902", "1901FF"],
)
def test_refuses_anything_that_smuggles_or_makes_no_sense(command):
    with pytest.raises(ForbiddenCommand):
        check(command)
