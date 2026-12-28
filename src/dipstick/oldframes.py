"""Replies from cars built before CAN (SAE J1850, ISO 9141, ISO 14230), one payload per computer.

The payloads have the shape a CAN car would send, so nothing after this has to know the difference.
"""

from collections.abc import Iterable
from typing import Literal

from dipstick.frames import GarbledReply

type Checksum = Literal["sum", "crc"]

_FAULTS = (0x43, 0x47, 0x4A)
_TEXTS = (0x02, 0x04, 0x06, 0x08, 0x0A)
"""Service 09 items too long for one line. Their lines are numbered."""


def crc(data: bytes) -> int:
    """The check byte of SAE J1850."""
    value = 0xFF
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value << 1 ^ 0x1D if value & 0x80 else value << 1) & 0xFF
    return value ^ 0xFF


def assemble_old(lines: Iterable[str], checksum: Checksum) -> dict[str, bytes]:
    """Join the lines of one reply. The key is the address of the computer that sent it."""
    parts: dict[str, list[bytes]] = {}
    for line in lines:
        sender, data = _open(line, checksum)
        parts.setdefault(sender, []).append(data)
    return {sender: _join(found) for sender, found in parts.items()}


def _open(line: str, checksum: Checksum) -> tuple[str, bytes]:
    try:
        frame = bytes.fromhex(line)
    except ValueError as error:
        raise GarbledReply(f"not a reply: {line!r}") from error
    if len(frame) < 5:
        raise GarbledReply(f"a line was cut short: {line!r}")
    body, check = frame[:-1], frame[-1]
    if check != (sum(body) & 0xFF if checksum == "sum" else crc(body)):
        raise GarbledReply(f"a line was damaged: {line!r}")
    sender, data = f"{body[2]:02X}", body[3:]
    if checksum == "sum" and body[0] & 0x80:  # ISO 14230 says how long the data is
        length = body[0] & 0x3F
        if not length:
            length, data = data[0], data[1:]
        if length != len(data):
            raise GarbledReply(f"a line has the wrong length: {line!r}")
    return sender, data


def _join(parts: list[bytes]) -> bytes:
    first = parts[0]
    if first[0] in _FAULTS:
        data = b"".join(part[1:] for part in parts)
        codes = [data[i : i + 2] for i in range(0, len(data) - 1, 2) if any(data[i : i + 2])]
        return bytes([first[0], len(codes)]) + b"".join(codes)
    if first[0] == 0x49 and len(first) > 2 and first[1] in _TEXTS:
        numbered = {part[2]: part[3:] for part in parts if len(part) > 2}
        if sorted(numbered) != list(range(1, len(parts) + 1)):
            raise GarbledReply("part of a long reply is missing")
        return first[:2] + b"\x01" + b"".join(numbered[n] for n in sorted(numbered))
    return first
