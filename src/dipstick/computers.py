"""The computers in a car: which ones there are, who made them, and what they complain about."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal

from dipstick.elm import Adapter, Address, NoReply
from dipstick.frames import GarbledReply
from dipstick.pids import decode_faults

type Progress = Callable[[int, int, str], None]

# Where each kind of computer lives. The short ones are from ISO 15765-4, which names only these two;
# every other short address is the maker's choice. The long ones are from SAE J2178-1.
_SHORT_ROLES = {"7E0": "Engine", "7E1": "Gearbox"}
_LONG_ROLES = (
    (range(0x10, 0x18), "Engine"),
    (range(0x18, 0x20), "Gearbox"),
    (range(0x28, 0x30), "Brakes"),
    (range(0x30, 0x38), "Steering"),
    (range(0x40, 0x58), "Body"),
    (range(0x58, 0x60), "Airbags"),
    (range(0x60, 0x70), "Instruments"),
    (range(0x98, 0xA0), "Climate"),
)

_IDENTITY = {
    "22F197": "Name",
    "22F187": "Part number",
    "22F189": "Software",
    "22F195": "Software number",
    "22F191": "Hardware",
    "22F18A": "Supplier",
    "22F18B": "Made",
}
_PRIVATE = {"22F190": "VIN", "22F18C": "Serial number"}

# Failing now, waiting to be confirmed, confirmed, or asking for the warning light. The other states
# only say that a test has not run yet, which is not a fault.
_NOW, _PENDING, _STORED, _LIGHT = 0x01, 0x04, 0x08, 0x80
_FAULTY = _NOW | _PENDING | _STORED | _LIGHT


@dataclass(frozen=True)
class Fault:
    code: str
    detail: str
    """How it failed, as the two digits the car gives. "00" means it does not say."""
    state: Literal["now", "stored", "pending"]
    warning_light: bool


def role_of(address: Address) -> str:
    """What lives at this address by common agreement. Empty if there is none."""
    if len(address.request) == 3:
        return _SHORT_ROLES.get(address.request, "")
    number = int(address.request[4:6], 16)
    return next((role for numbers, role in _LONG_ROLES if number in numbers), "")


def find(
    adapter: Adapter,
    known: Iterable[Address] = (),
    deep: bool = False,
    on_progress: Progress = lambda done, total, label: None,
) -> list[Address]:
    """Knock on the doors where computers usually live, those already known, and with ``deep`` all of them."""
    if adapter.long_addresses is None:
        return []
    if adapter.long_addresses:
        numbers: Iterable[int] = range(0x100) if deep else (n for numbers, _ in _LONG_ROLES for n in numbers)
        usual = [f"18DA{n:02X}F1" for n in numbers if n != 0xF1]  # F1 is us
    else:
        usual = [f"7E{n}" for n in range(8)]
        if deep:
            usual += [f"{n:03X}" for n in (*range(0x700, 0x7DF), *range(0x7F0, 0x800))]
    doors = list(dict.fromkeys([address.request for address in known] + usual))
    found: list[Address] = []
    voices: set[str] = set()
    for done, request in enumerate(doors):
        on_progress(done, len(doors), "Looking for computers")
        if request in voices:
            continue
        for reply in adapter.knock(request):
            if reply not in voices:
                voices.add(reply)
                found.append(Address(request, reply))
    return sorted(found, key=lambda address: address.request)


def identify(adapter: Adapter, address: Address, private: bool = False) -> dict[str, str]:
    """What a computer says about itself. The VIN and serial number only when asked for."""
    identity = {}
    for command, label in (_IDENTITY | (_PRIVATE if private else {})).items():
        try:
            payload = adapter.ask(address, command)
        except NoReply:
            continue
        if payload and (text := _date(payload[3:]) if label == "Made" else _text(payload[3:])):
            identity[label] = text
    return identity


def read_faults(adapter: Adapter, address: Address) -> list[Fault] | None:
    """Fault codes of one computer. None if it did not say, which is not the same as none."""
    try:
        payload = adapter.ask(address, f"1902{_FAULTY:02X}")
    except NoReply:
        return None
    if payload is None:
        return None
    records = payload[3:]
    if len(records) % 4:
        raise GarbledReply("a list of fault codes ended early")
    faults = []
    for start in range(0, len(records), 4):
        record, status = records[start : start + 4], records[start + 3]
        if status & _FAULTY and (codes := decode_faults(b"\x01" + record[:2])):
            state: Literal["now", "stored", "pending"] = (
                "now" if status & _NOW else "stored" if status & (_STORED | _LIGHT) else "pending"
            )
            faults.append(Fault(codes[0], f"{record[2]:02X}", state, bool(status & _LIGHT)))
    return faults


def _text(data: bytes) -> str:
    """Letters if they are letters, otherwise the bytes as they are."""
    trimmed = data.strip(b"\0 \xff\xaa\x55")
    if trimmed and all(0x20 <= byte < 0x7F for byte in trimmed):
        return trimmed.decode("ascii")
    return data.hex().upper() if any(data) else ""


def _date(data: bytes) -> str:
    digits = data.hex()
    if len(digits) == 8 and digits.isdecimal() and digits.startswith(("19", "20")):
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:]}"
    return _text(data)
