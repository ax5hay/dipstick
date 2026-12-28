"""What the car has checked about itself: readiness, its own test results, and the freeze frame."""

from collections.abc import Callable
from dataclasses import dataclass

from dipstick.pids import BITMAPS, Reading, decode, decode_faults, supported_pids

# The bit each self-test has in PID 01 (SAE J1979). None is a reserved bit.
_COMMON = ("Misfire", "Fuel system", "Components")
_SPARK = (
    "Catalyst",
    "Heated catalyst",
    "Evaporative system",
    "Secondary air",
    "Petrol particulate filter",
    "Oxygen sensor",
    "Oxygen sensor heater",
    "EGR and VVT",
)
_DIESEL = (
    "NMHC catalyst",
    "NOx aftertreatment",
    None,
    "Boost pressure",
    None,
    "Exhaust gas sensor",
    "Particulate filter",
    "EGR and VVT",
)

# How to turn a test's two-byte numbers into a unit (SAE J1979 unit and scaling IDs):
# size of one step, unit, and where zero is. IDs from 0x80 up are signed.
_SCALINGS: dict[int, tuple[float, str, float]] = {
    0x01: (1, "", 0),
    0x02: (0.1, "", 0),
    0x03: (0.01, "", 0),
    0x04: (0.001, "", 0),
    0x05: (0.0000305, "", 0),
    0x06: (0.000305, "", 0),
    0x07: (0.25, "rpm", 0),
    0x08: (0.01, "km/h", 0),
    0x09: (1, "km/h", 0),
    0x0A: (0.122, "mV", 0),
    0x0B: (0.001, "V", 0),
    0x0C: (0.01, "V", 0),
    0x0D: (0.00390625, "mA", 0),
    0x0E: (0.001, "A", 0),
    0x0F: (0.01, "A", 0),
    0x10: (1, "ms", 0),
    0x11: (100, "ms", 0),
    0x12: (1, "s", 0),
    0x13: (1, "mΩ", 0),
    0x14: (1, "Ω", 0),
    0x15: (1, "kΩ", 0),
    0x16: (0.1, "°C", -40),
    0x17: (0.01, "kPa", 0),
    0x18: (0.0117, "kPa", 0),
    0x19: (0.079, "kPa", 0),
    0x1A: (1, "kPa", 0),
    0x1B: (10, "kPa", 0),
    0x1C: (0.01, "°", 0),
    0x1D: (0.5, "°", 0),
    0x1E: (0.0000305, "", 0),
    0x1F: (0.05, "", 0),
    0x20: (0.00390625, "", 0),
    0x21: (1, "mHz", 0),
    0x22: (1, "Hz", 0),
    0x23: (1, "kHz", 0),
    0x24: (1, "", 0),
    0x25: (1, "km", 0),
    0x26: (0.1, "mV/ms", 0),
    0x27: (0.01, "g/s", 0),
    0x28: (1, "g/s", 0),
    0x29: (0.25, "Pa/s", 0),
    0x2A: (0.001, "kg/h", 0),
    0x2B: (1, "", 0),
    0x2C: (0.01, "g", 0),
    0x2D: (0.01, "mg", 0),
    0x2F: (0.01, "%", 0),
    0x30: (0.001526, "%", 0),
    0x31: (0.001, "L", 0),
    0x32: (0.0000305, "in", 0),
    0x33: (0.00024414, "", 0),
    0x34: (1, "min", 0),
    0x35: (10, "ms", 0),
    0x36: (0.01, "g", 0),
    0x37: (0.1, "g", 0),
    0x38: (1, "g", 0),
    0x39: (0.01, "%", -327.68),
    0x3A: (0.001, "g", 0),
    0x3B: (0.0001, "g", 0),
    0x3C: (0.1, "µs", 0),
    0x3D: (0.01, "mA", 0),
    0x3E: (0.00006103516, "mm²", 0),
    0x3F: (0.01, "L", 0),
    0x40: (1, "ppm", 0),
    0x41: (0.01, "µA", 0),
    0x81: (1, "", 0),
    0x82: (0.1, "", 0),
    0x83: (0.01, "", 0),
    0x84: (0.001, "", 0),
    0x85: (0.0000305, "", 0),
    0x86: (0.000305, "", 0),
    0x87: (1, "ppm", 0),
    0x8A: (0.122, "mV", 0),
    0x8B: (0.001, "V", 0),
    0x8C: (0.01, "V", 0),
    0x8D: (0.00390625, "mA", 0),
    0x8E: (0.001, "A", 0),
    0x90: (1, "ms", 0),
    0x96: (0.1, "°C", 0),
    0x99: (0.1, "kPa", 0),
    0x9C: (0.01, "°", 0),
    0x9D: (0.5, "°", 0),
    0xA8: (1, "g/s", 0),
    0xA9: (0.25, "Pa/s", 0),
    0xAD: (0.01, "mg", 0),
    0xAE: (0.1, "mg", 0),
    0xAF: (0.01, "%", 0),
    0xB0: (0.003052, "%", 0),
    0xB1: (2, "mV/s", 0),
    0xFC: (0.01, "kPa", 0),
    0xFD: (0.001, "kPa", 0),
    0xFE: (0.25, "Pa", 0),
}
_RECORD = 9  # monitor, test, scaling, then value, lowest and highest, two bytes each


@dataclass(frozen=True)
class Monitor:
    name: str
    ready: bool


@dataclass(frozen=True)
class TestResult:
    monitor: int
    test: int
    value: float
    low: float
    high: float
    unit: str
    passed: bool


def readiness(data: bytes) -> list[Monitor]:
    """The self-tests this car has, from the four bytes of PID 01, and whether each has run."""
    if len(data) < 4:
        return []
    common, supported, waiting = data[1], data[2], data[3]
    monitors = [
        Monitor(name, not common >> (bit + 4) & 1) for bit, name in enumerate(_COMMON) if common >> bit & 1
    ]
    # Bit 3 says which kind of engine it is, and so what the other two bytes are about.
    for bit, name in enumerate(_DIESEL if common & 0x08 else _SPARK):
        if name and supported >> bit & 1:
            monitors.append(Monitor(name, not waiting >> bit & 1))
    return monitors


def test_results(payload: bytes) -> list[TestResult]:
    """Results in a service 06 reply from a CAN car. One in a scaling not listed here is left out."""
    results = []
    for start in range(1, len(payload) - _RECORD + 1, _RECORD):
        monitor, test, scaling = payload[start : start + 3]
        if scaling not in _SCALINGS:
            continue
        step, unit, zero = _SCALINGS[scaling]
        value, low, high = (
            round(int.from_bytes(payload[i : i + 2], signed=scaling >= 0x80) * step + zero, 7)
            for i in range(start + 3, start + _RECORD, 2)
        )
        results.append(TestResult(monitor, test, value, low, high, unit, low <= value <= high))
    return results


def freeze_frame(ask: Callable[[str], dict[str, bytes]]) -> tuple[str, list[Reading]] | None:
    """The code that made the car keep a snapshot, and what was in it. None if there is none."""
    stored = {
        ecu: codes[0]
        for ecu, reply in ask("020200").items()
        if (codes := decode_faults(b"\x01" + reply[3:5]))
    }
    if not stored:
        return None
    ecu = min(stored)  # by address, so the engine computer comes first

    def answer(pid: int) -> bytes:
        # A reply repeats the service, the PID and the frame number before the data.
        return ask(f"02{pid:02X}00").get(ecu, b"")[3:]

    supported: list[int] = []
    for base in BITMAPS:
        supported += supported_pids(base, answer(base))
        if base + 0x20 not in supported:
            break
    readings = [
        reading
        for pid in supported
        if pid != 0x02 and pid not in BITMAPS
        for reading in decode(pid, answer(pid))
    ]
    return stored[ecu], readings
