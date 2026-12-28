"""CAN frames, as an ELM327 prints them, joined into one payload per ECU (ISO 15765-2)."""

from collections.abc import Iterable
from dataclasses import dataclass, field


class GarbledReply(ValueError):
    """The reply was damaged on the way. Ask again; never guess."""


@dataclass
class _Long:
    length: int
    first: bytes
    rest: list[tuple[int, bytes]] = field(default_factory=list)

    def join(self) -> bytes:
        # The counter is one hex digit, so it wraps: 1..F, 0, 1... A frame belongs to the lap that
        # puts it nearest to where it arrived, which also forgives neighbours that swapped places.
        numbered: dict[int, bytes] = {}
        for arrival, (counter, data) in enumerate(self.rest, start=1):
            lap = round((arrival - counter) / 16)
            numbered[counter + 16 * lap] = data
        if sorted(numbered) != list(range(1, len(self.rest) + 1)):
            raise GarbledReply("part of a long reply is missing")
        body = self.first + b"".join(numbered[i] for i in sorted(numbered))
        if len(body) < self.length:
            raise GarbledReply("a long reply ended early")
        return body[: self.length]


def assemble(lines: Iterable[str], id_length: int) -> dict[str, bytes]:
    """Join the lines of one reply. ``id_length`` is 3 for 11-bit CAN addresses and 8 for 29-bit."""
    done: dict[str, bytes] = {}
    long: dict[str, _Long] = {}
    for line in lines:
        text = line.replace(" ", "")
        ecu = text[:id_length]
        try:
            frame = bytes.fromhex(text[id_length:])
        except ValueError as error:
            raise GarbledReply(f"not a CAN frame: {line!r}") from error
        if not frame:
            raise GarbledReply(f"an empty frame: {line!r}")
        kind, low = frame[0] >> 4, frame[0] & 0x0F
        if kind == 0:
            if len(frame) < 1 + low:
                raise GarbledReply(f"a frame was cut short: {line!r}")
            done[ecu] = frame[1 : 1 + low]
        elif kind == 1 and len(frame) >= 2:
            long[ecu] = _Long(length=low << 8 | frame[1], first=frame[2:])
        elif kind == 2 and ecu in long:
            long[ecu].rest.append((low, frame[1:]))
        else:
            raise GarbledReply(f"an unexpected frame: {line!r}")
    return done | {ecu: message.join() for ecu, message in long.items()}
