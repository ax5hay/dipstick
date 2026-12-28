"""Finding the adapter without poking at the speakers."""

from types import SimpleNamespace

import pytest
from bleak.exc import BleakError

from dipstick import discover
from dipstick.discover import looks_like_adapter, serial_candidates


@pytest.mark.parametrize(
    "name", ["OBDII", "V-LINK", "vLinker MC", "OBDLink MX+", "ELM327", "VEEPEAK", "obd2-SPPslave"]
)
def test_knows_an_adapter_by_name(name):
    assert looks_like_adapter(name)


@pytest.mark.parametrize(
    "name", ["JBLPartyBox", "Bluetooth-Incoming-Port", "debug-console", "Soundbar20", "", None]
)
def test_leaves_everything_else_alone(name):
    assert not looks_like_adapter(name)


def port(device, vid=None):
    return SimpleNamespace(device=device, vid=vid, description="n/a")


def test_paired_bluetooth_adapters_are_found_among_the_speakers():
    found = serial_candidates(
        [port("/dev/cu.JBLPartyBox"), port("/dev/cu.OBDII"), port("/dev/cu.debug-console")]
    )
    assert [(c.address, c.kind) for c in found] == [("/dev/cu.OBDII", "Bluetooth")]


def test_a_usb_cable_is_a_candidate_whatever_it_is_called():
    [found] = serial_candidates([port("/dev/cu.usbserial-1410", vid=0x1A86)])
    assert found.kind == "USB"


def test_a_radio_that_fails_is_reported_and_does_not_hide_the_rest(monkeypatch, capsys):
    async def broken(timeout):
        raise BleakError("Bluetooth is turned off")

    monkeypatch.setattr(discover.BleakScanner, "discover", broken)
    monkeypatch.setattr(discover.list_ports, "comports", lambda: [port("/dev/cu.OBDII")])
    assert [c.name for c in discover.search(0)] == ["OBDII"]
    assert "Bluetooth is turned off" in capsys.readouterr().err


def test_windows_and_linux_do_not_say_which_bluetooth_device_a_port_is():
    windows = SimpleNamespace(
        device="COM5", vid=None, description="Standard Serial over Bluetooth link (COM5)"
    )
    printer = SimpleNamespace(device="COM1", vid=None, description="Communications Port (COM1)")
    found = serial_candidates([windows, printer, port("/dev/rfcomm0"), port("/dev/ttyS0")])
    assert [(c.address, c.kind) for c in found] == [("COM5", "Bluetooth"), ("/dev/rfcomm0", "Bluetooth")]
    # They are offered, but the person has to choose: the name does not say it is an adapter.
    assert not any(looks_like_adapter(c.name) for c in found)
