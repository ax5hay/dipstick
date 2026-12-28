"""Ways to reach the adapter. Each one moves bytes and knows nothing about cars."""

import asyncio
import contextlib
import threading
import time
from collections.abc import Callable, Coroutine, Iterable
from typing import Any, Protocol

import serial
from bleak import BleakClient


class TransportTimeout(Exception):
    """Nothing complete arrived in time. The link may still be fine."""


class ConnectionLost(Exception):
    """The adapter is gone: unplugged, out of range, or it refused the connection."""


class Transport(Protocol):
    name: str

    def write(self, data: bytes) -> None: ...

    def read_until(self, end: bytes, timeout: float) -> bytes:
        """Bytes up to and including ``end``, or :class:`TransportTimeout`."""
        ...

    def discard(self) -> None:
        """Forget anything that has arrived and not been read."""
        ...

    def close(self) -> None: ...


def open_transport(address: str, baud: int = 38400) -> Transport:
    """Connect to a serial port (``/dev/...``, ``COM3``, ``socket://...``) or a Bluetooth LE address."""
    if address.startswith(("/dev/", "COM", "socket://")):
        return SerialTransport(address, baud)
    return BleTransport(address)


class SerialTransport:
    """USB cables, and classic Bluetooth once paired: the system shows both as serial ports."""

    def __init__(self, port: str, baud: int = 38400) -> None:
        self.name = port
        try:
            # The baud rate matters for USB only; Bluetooth ignores it.
            self._port = serial.serial_for_url(port, baudrate=baud, timeout=0.05, write_timeout=3)
        except (serial.SerialException, OSError) as error:
            raise ConnectionLost(f"Could not open {port}: {error}") from error

    def write(self, data: bytes) -> None:
        try:
            self._port.write(data)
        except (serial.SerialException, OSError) as error:
            raise ConnectionLost(f"Lost the adapter while sending: {error}") from error

    def read_until(self, end: bytes, timeout: float) -> bytes:
        deadline = time.monotonic() + timeout
        reply = b""
        while not reply.endswith(end):
            if time.monotonic() > deadline:
                raise TransportTimeout
            try:
                reply += self._port.read(1)
            except (serial.SerialException, OSError) as error:
                raise ConnectionLost(f"Lost the adapter while listening: {error}") from error
        return reply

    def discard(self) -> None:
        try:
            self._port.reset_input_buffer()
        except (serial.SerialException, OSError) as error:
            raise ConnectionLost(f"Lost the adapter: {error}") from error

    def close(self) -> None:
        with contextlib.suppress(serial.SerialException, OSError):
            self._port.close()


_BLUETOOTH_BASE = "-0000-1000-8000-00805f9b34fb"

KNOWN_SERVICES = (
    "0000fff0" + _BLUETOOTH_BASE,
    "0000ffe0" + _BLUETOOTH_BASE,
    "000018f0" + _BLUETOOTH_BASE,
    "e7810a71-73ae-499d-8c15-faa9aef0c3f2",
    "49535343-fe7d-4ae5-8fa9-9fafd205e455",
)
"""Services that Bluetooth LE adapters are commonly built on. There is no standard one."""


def pick_channel(services: Iterable[Any]) -> tuple[Any, Any]:
    """The pair of characteristics to listen and talk on."""

    def rank(service: Any) -> int:
        return KNOWN_SERVICES.index(service.uuid) if service.uuid in KNOWN_SERVICES else len(KNOWN_SERVICES)

    for service in sorted(services, key=rank):
        standard = service.uuid.startswith("000018") and service.uuid.endswith(_BLUETOOTH_BASE)
        if standard and service.uuid not in KNOWN_SERVICES:
            continue  # battery level, device name and the like
        listen = [c for c in service.characteristics if {"notify", "indicate"} & set(c.properties)]
        talk = [c for c in service.characteristics if {"write", "write-without-response"} & set(c.properties)]
        if listen and talk:
            return listen[0], talk[0]
    raise ConnectionLost("This Bluetooth LE device has no channel a scan tool could use")


class BleTransport:
    """Bluetooth LE adapters, which never show up as a serial port."""

    def __init__(self, address: str, client_factory: Callable[..., Any] = BleakClient) -> None:
        self.name = address
        self._buffer = bytearray()
        self._changed = threading.Condition()
        self._lost = False
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._thread.start()
        try:
            self._run(self._connect(address, client_factory), timeout=30)
        except BaseException:
            self._stop_loop()
            raise

    async def _connect(self, address: str, client_factory: Callable[..., Any]) -> None:
        self._client = client_factory(address, disconnected_callback=self._on_lost)
        await self._client.connect()
        listen, self._talk = pick_channel(self._client.services)
        self._confirmed = "write-without-response" not in self._talk.properties
        await self._client.start_notify(listen, self._on_data)

    def _on_data(self, _channel: Any, data: bytearray) -> None:
        with self._changed:
            self._buffer += data
            self._changed.notify_all()

    def _on_lost(self, _client: Any) -> None:
        with self._changed:
            self._lost = True
            self._changed.notify_all()

    def write(self, data: bytes) -> None:
        async def send() -> None:
            size = 20 if self._confirmed else self._talk.max_write_without_response_size
            for start in range(0, len(data), size):
                await self._client.write_gatt_char(
                    self._talk, data[start : start + size], response=self._confirmed
                )

        self._run(send(), timeout=5)

    def read_until(self, end: bytes, timeout: float) -> bytes:
        with self._changed:
            self._changed.wait_for(lambda: self._lost or end in self._buffer, timeout)
            found = self._buffer.find(end)
            if found >= 0:
                reply = bytes(self._buffer[: found + len(end)])
                del self._buffer[: found + len(end)]
                return reply
            if self._lost:
                raise ConnectionLost("The Bluetooth LE adapter disconnected")
            raise TransportTimeout

    def discard(self) -> None:
        with self._changed:
            self._buffer.clear()

    def close(self) -> None:
        with contextlib.suppress(ConnectionLost):
            self._run(self._client.disconnect(), timeout=5)
        self._stop_loop()

    def _run(self, work: Coroutine[Any, Any, None], timeout: float) -> None:
        future = asyncio.run_coroutine_threadsafe(work, self._loop)
        try:
            future.result(timeout)
        except ConnectionLost:
            raise
        except Exception as error:  # bleak raises a different family of errors on each system
            future.cancel()
            raise ConnectionLost(f"Bluetooth LE: {error or type(error).__name__}") from error

    def _stop_loop(self) -> None:
        self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)
        self._loop.close()
