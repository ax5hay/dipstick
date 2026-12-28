"""Finding the adapter. This only looks at names: it never opens a port to see what is there."""

import asyncio
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from bleak import BleakScanner
from bleak.exc import BleakError
from serial.tools import list_ports

_ADAPTER_NAME = re.compile(
    r"obd|elm.?327|v-?link|veepeak|konnwei|carista|kiwi|viecar|vgate|icar", re.IGNORECASE
)


@dataclass(frozen=True)
class Candidate:
    address: str
    name: str
    kind: str


def looks_like_adapter(name: str | None) -> bool:
    return bool(name and _ADAPTER_NAME.search(name))


def serial_candidates(ports: Iterable[Any] | None = None) -> list[Candidate]:
    """USB serial cables, and paired Bluetooth devices that are, or might be, an adapter."""
    found = []
    for port in list_ports.comports() if ports is None else ports:
        name = port.device.rsplit("/", 1)[-1].removeprefix("cu.")
        if port.vid is not None:
            found.append(Candidate(port.device, name, "USB"))
        elif looks_like_adapter(name) or looks_like_adapter(port.description):
            found.append(Candidate(port.device, name, "Bluetooth"))
        elif "bluetooth link" in (port.description or "").lower() or name.startswith("rfcomm"):
            # Windows and Linux do not say what is at the other end, so the person has to.
            found.append(Candidate(port.device, name, "Bluetooth"))
    return found


def ble_candidates(seconds: float) -> list[Candidate]:
    """Bluetooth LE devices nearby that are named like an adapter."""
    devices = asyncio.run(BleakScanner.discover(timeout=seconds))
    return [Candidate(d.address, d.name or "", "Bluetooth LE") for d in devices if looks_like_adapter(d.name)]


def search(seconds: float) -> list[Candidate]:
    found = serial_candidates()
    try:
        found += ble_candidates(seconds)
    except (BleakError, OSError) as error:
        print(f"Could not look for Bluetooth LE adapters: {error}", file=sys.stderr)
    return found
