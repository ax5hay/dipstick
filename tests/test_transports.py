"""Serial, over a real pseudo-terminal, and Bluetooth LE, over a stand-in for the radio."""

import os
import threading
from types import SimpleNamespace

import pytest

from dipstick.elm import Adapter
from dipstick.scan import run_scan
from dipstick.simulator import SimulatedElm
from dipstick.transports import (
    BleTransport,
    ConnectionLost,
    SerialTransport,
    TransportTimeout,
    open_transport,
    pick_channel,
)


@pytest.fixture
def serial_port():
    """The simulated adapter behind a port the operating system treats as a serial device."""
    tty = pytest.importorskip("tty", reason="Windows has no pseudo-terminals", exc_type=ImportError)
    ours, theirs = os.openpty()
    tty.setraw(theirs)
    elm = SimulatedElm()

    def serve():
        command = b""
        while True:
            try:
                byte = os.read(ours, 1)
            except OSError:
                return
            if not byte:
                return
            if byte == b"\r":
                os.write(ours, (elm.reply(command.decode()) or "").encode())
                command = b""
            else:
                command += byte

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    yield os.ttyname(theirs)
    os.close(theirs)
    thread.join(timeout=2)
    os.close(ours)


def test_a_whole_scan_over_a_serial_port(serial_port):
    transport = SerialTransport(serial_port)
    try:
        scan = run_scan(Adapter(transport))
    finally:
        transport.close()
    assert scan.ended_early is None
    assert any(r.name == "Engine speed" and r.value == 800 for r in scan.ecus["7E8"].readings)


def test_serial_silence_is_a_timeout(serial_port):
    transport = SerialTransport(serial_port)
    try:
        with pytest.raises(TransportTimeout):
            transport.read_until(b">", timeout=0.1)
    finally:
        transport.close()


def test_a_port_that_is_not_there_is_a_lost_connection():
    with pytest.raises(ConnectionLost):
        SerialTransport("/dev/cu.not-a-real-adapter")


def channel(uuid, *properties):
    return SimpleNamespace(uuid=uuid, properties=list(properties), max_write_without_response_size=20)


def service(uuid, *channels):
    return SimpleNamespace(uuid=uuid, characteristics=list(channels))


BATTERY = service("0000180f-0000-1000-8000-00805f9b34fb", channel("battery", "notify", "write"))
UNKNOWN = service("12345678-0000-1000-8000-00805f9b34fb", channel("n", "notify"), channel("w", "write"))
KNOWN = service(
    "0000fff0-0000-1000-8000-00805f9b34fb",
    channel("fff1", "notify"),
    channel("fff2", "write-without-response"),
)


def test_prefers_the_service_adapters_are_known_to_use():
    listen, talk = pick_channel([BATTERY, UNKNOWN, KNOWN])
    assert (listen.uuid, talk.uuid) == ("fff1", "fff2")


def test_falls_back_to_any_service_that_can_hold_a_conversation():
    listen, talk = pick_channel([BATTERY, UNKNOWN])
    assert (listen.uuid, talk.uuid) == ("n", "w")


def test_a_device_with_nothing_to_talk_to_is_refused():
    with pytest.raises(ConnectionLost):
        pick_channel([BATTERY])


class FakeRadio:
    """Behaves like bleak's client, with the simulated adapter on the far side."""

    last = None

    def __init__(self, address, disconnected_callback):
        self.address, self.on_lost = address, disconnected_callback
        self.elm, self.services = SimulatedElm(), [KNOWN]
        self.command, self.largest_write = b"", 0
        FakeRadio.last = self

    async def connect(self):
        pass

    async def disconnect(self):
        self.on_lost(self)

    async def start_notify(self, channel, callback):
        self.notify = callback

    async def write_gatt_char(self, channel, data, response):
        self.largest_write = max(self.largest_write, len(data))
        assert response is False
        self.command += data
        if self.command.endswith(b"\r"):
            reply = (self.elm.reply(self.command.decode().strip()) or "").encode()
            self.command = b""
            for i in range(0, len(reply), 20):  # the radio delivers small pieces
                self.notify(channel, bytearray(reply[i : i + 20]))


def test_a_whole_scan_over_bluetooth_le():
    transport = BleTransport("AA-BB", client_factory=FakeRadio)
    try:
        scan = run_scan(Adapter(transport), include_vin=True)
    finally:
        transport.close()
    assert scan.ended_early is None
    assert scan.vin == "SIMULATEDCAR00001"
    assert FakeRadio.last.largest_write <= 20


def test_losing_the_radio_is_noticed_at_once():
    transport = BleTransport("AA-BB", client_factory=FakeRadio)
    try:
        FakeRadio.last.on_lost(None)
        with pytest.raises(ConnectionLost):
            transport.read_until(b">", timeout=30)
    finally:
        transport.close()


def test_a_radio_that_cannot_connect_is_a_lost_connection():
    class Unreachable(FakeRadio):
        async def connect(self):
            raise TimeoutError

    with pytest.raises(ConnectionLost):
        BleTransport("AA-BB", client_factory=Unreachable)


def test_the_address_decides_the_kind_of_link(serial_port):
    transport = open_transport(serial_port)
    transport.close()
    assert isinstance(transport, SerialTransport)
