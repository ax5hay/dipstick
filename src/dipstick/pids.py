"""What the standard engine readings mean (SAE J1979, service 01), with a diesel in mind.

Only formulas checked against a published source are here. Anything else a car supports is still
recorded, as raw bytes, so a formula added later works on old scans too.
"""

from collections.abc import Callable
from dataclasses import dataclass

type Value = float | int | str


@dataclass(frozen=True)
class Reading:
    pid: int
    name: str
    value: Value
    unit: str


@dataclass(frozen=True)
class _Formula:
    name: str
    unit: str
    size: int
    convert: Callable[[bytes], Value]


def _word(data: bytes) -> int:
    return int.from_bytes(data[:2])


def _percent(data: bytes) -> float:
    return data[0] * 100 / 255


def _celsius(data: bytes) -> int:
    return data[0] - 40


def _torque(data: bytes) -> int:
    return data[0] - 125


def _trim(byte: int) -> float:
    return byte * 100 / 128 - 100


def _ratio(data: bytes) -> float:
    """Air-fuel ratio against the ideal one (lambda), so 1 is neither rich nor lean."""
    return _word(data) * 2 / 65536


def _catalyst(data: bytes) -> float:
    return _word(data) / 10 - 40


def _trim_of(bank: int, span: str) -> _Formula:
    return _Formula(f"{span} term fuel trim, bank {bank}", "%", 1, lambda d: _trim(d[0]))


_FUELS = {1: "Petrol", 2: "Methanol", 3: "Ethanol", 4: "Diesel", 5: "LPG", 6: "CNG", 8: "Electric"}
_STANDARDS = {
    1: "OBD-II (California)",
    6: "EOBD",
    7: "EOBD and OBD-II",
    31: "India OBD I",
    32: "India OBD II",
}

_FORMULAS: dict[int, _Formula] = {
    0x04: _Formula("Engine load", "%", 1, _percent),
    0x05: _Formula("Coolant temperature", "°C", 1, _celsius),
    0x06: _trim_of(1, "Short"),
    0x07: _trim_of(1, "Long"),
    0x08: _trim_of(2, "Short"),
    0x09: _trim_of(2, "Long"),
    0x0A: _Formula("Fuel pressure", "kPa", 1, lambda d: d[0] * 3),
    0x0B: _Formula("Intake manifold pressure", "kPa", 1, lambda d: d[0]),
    0x0C: _Formula("Engine speed", "rpm", 2, lambda d: _word(d) / 4),
    0x0D: _Formula("Road speed", "km/h", 1, lambda d: d[0]),
    0x0E: _Formula("Ignition timing advance", "°", 1, lambda d: d[0] / 2 - 64),
    0x0F: _Formula("Intake air temperature", "°C", 1, _celsius),
    0x10: _Formula("Air flow", "g/s", 2, lambda d: _word(d) / 100),
    0x11: _Formula("Throttle position", "%", 1, _percent),
    0x1C: _Formula("OBD standard", "", 1, lambda d: _STANDARDS.get(d[0], f"code {d[0]}")),
    0x1F: _Formula("Time since engine start", "s", 2, _word),
    0x21: _Formula("Distance with check engine light on", "km", 2, _word),
    0x22: _Formula("Fuel rail pressure, relative", "kPa", 2, lambda d: _word(d) * 0.079),
    0x23: _Formula("Fuel rail pressure", "kPa", 2, lambda d: _word(d) * 10),
    0x2C: _Formula("EGR commanded", "%", 1, _percent),
    0x2D: _Formula("EGR error", "%", 1, lambda d: d[0] * 100 / 128 - 100),
    0x2E: _Formula("Evaporative purge commanded", "%", 1, _percent),
    0x2F: _Formula("Fuel level", "%", 1, _percent),
    0x30: _Formula("Warm-ups since faults cleared", "", 1, lambda d: d[0]),
    0x31: _Formula("Distance since faults cleared", "km", 2, _word),
    0x32: _Formula("Evaporative system pressure", "Pa", 2, lambda d: int.from_bytes(d[:2], signed=True) / 4),
    0x33: _Formula("Barometric pressure", "kPa", 1, lambda d: d[0]),
    0x3C: _Formula("Catalyst temperature, bank 1 sensor 1", "°C", 2, _catalyst),
    0x3D: _Formula("Catalyst temperature, bank 2 sensor 1", "°C", 2, _catalyst),
    0x3E: _Formula("Catalyst temperature, bank 1 sensor 2", "°C", 2, _catalyst),
    0x3F: _Formula("Catalyst temperature, bank 2 sensor 2", "°C", 2, _catalyst),
    0x42: _Formula("Control module voltage", "V", 2, lambda d: _word(d) / 1000),
    0x43: _Formula("Absolute load", "%", 2, lambda d: _word(d) * 100 / 255),
    0x44: _Formula("Air-fuel ratio commanded", "λ", 2, _ratio),
    0x45: _Formula("Relative throttle position", "%", 1, _percent),
    0x46: _Formula("Outside air temperature", "°C", 1, _celsius),
    0x47: _Formula("Throttle position B", "%", 1, _percent),
    0x48: _Formula("Throttle position C", "%", 1, _percent),
    0x49: _Formula("Accelerator pedal D", "%", 1, _percent),
    0x4A: _Formula("Accelerator pedal E", "%", 1, _percent),
    0x4B: _Formula("Accelerator pedal F", "%", 1, _percent),
    0x4C: _Formula("Throttle commanded", "%", 1, _percent),
    0x4D: _Formula("Time with check engine light on", "min", 2, _word),
    0x4E: _Formula("Time since faults cleared", "min", 2, _word),
    0x51: _Formula("Fuel type", "", 1, lambda d: _FUELS.get(d[0], f"code {d[0]}")),
    0x52: _Formula("Ethanol in fuel", "%", 1, _percent),
    0x59: _Formula("Fuel rail pressure, absolute", "kPa", 2, lambda d: _word(d) * 10),
    0x5A: _Formula("Relative accelerator pedal", "%", 1, _percent),
    0x5B: _Formula("Hybrid battery charge", "%", 1, _percent),
    0x5C: _Formula("Oil temperature", "°C", 1, _celsius),
    0x5D: _Formula("Injection timing", "°", 2, lambda d: _word(d) / 128 - 210),
    0x5E: _Formula("Fuel rate", "L/h", 2, lambda d: _word(d) / 20),
    0x61: _Formula("Torque asked for", "%", 1, _torque),
    0x62: _Formula("Torque delivered", "%", 1, _torque),
    0x63: _Formula("Reference torque", "Nm", 2, _word),
    0xA6: _Formula("Odometer", "km", 4, lambda d: int.from_bytes(d[:4]) / 10),
}

# Up to four temperature sensors, behind a byte that says which of them the car has.
_SENSOR_GROUPS = {0x78: "Exhaust temperature", 0x7C: "Particulate filter temperature"}

# Each oxygen sensor PID carries two values. Which PIDs a car has depends on the kind of sensor it has.
_NARROW = range(0x14, 0x1C)  # a voltage and the fuel trim that follows from it
_WIDE_VOLTS = range(0x24, 0x2C)  # the air-fuel ratio and a voltage
_WIDE_AMPS = range(0x34, 0x3C)  # the air-fuel ratio and a current

BITMAPS = range(0x00, 0x100, 0x20)
"""PIDs whose answer is a map of which of the next 32 PIDs are supported."""


def decode(pid: int, data: bytes) -> list[Reading]:
    """Readings held in one reply. Empty if the PID is unknown here or the reply is too short."""
    if pid == 0x01 and len(data) >= 4:
        return [
            Reading(pid, "Check engine light", "on" if data[0] & 0x80 else "off", ""),
            Reading(pid, "Stored fault count", data[0] & 0x7F, ""),
        ]
    if pid in _SENSOR_GROUPS and len(data) >= 9:
        return [
            Reading(pid, f"{_SENSOR_GROUPS[pid]} {i + 1}", round(_word(data[1 + 2 * i :]) / 10 - 40, 1), "°C")
            for i in range(4)
            if data[0] >> i & 1
        ]
    if pid in _NARROW or pid in _WIDE_VOLTS or pid in _WIDE_AMPS:
        return _oxygen_sensor(pid, data)
    formula = _FORMULAS.get(pid)
    if formula is None or len(data) < formula.size:
        return []
    value = formula.convert(data)
    return [Reading(pid, formula.name, round(value, 2) if isinstance(value, float) else value, formula.unit)]


def _oxygen_sensor(pid: int, data: bytes) -> list[Reading]:
    if pid in _NARROW:
        if len(data) < 2:
            return []
        name = f"Oxygen sensor {pid - _NARROW.start + 1}"
        readings = [Reading(pid, f"{name} voltage", data[0] / 200, "V")]
        if data[1] != 0xFF:  # this sensor takes no part in the trim
            readings.append(Reading(pid, f"{name} fuel trim", round(_trim(data[1]), 2), "%"))
        return readings
    if len(data) < 4:
        return []
    second = _word(data[2:])
    if pid in _WIDE_VOLTS:
        number, what, value, unit = pid - _WIDE_VOLTS.start + 1, "voltage", second * 8 / 65536, "V"
    else:
        number, what, value, unit = pid - _WIDE_AMPS.start + 1, "current", second / 256 - 128, "mA"
    return [
        Reading(pid, f"Oxygen sensor {number} air-fuel ratio", round(_ratio(data), 3), "λ"),
        Reading(pid, f"Oxygen sensor {number} {what}", round(value, 3), unit),
    ]


def supported_pids(base: int, data: bytes) -> list[int]:
    """The PIDs a support bitmap marks, where ``base`` is the PID that was asked."""
    bits = int.from_bytes(data[:4])
    return [base + i for i in range(1, 33) if bits >> (32 - i) & 1]


def decode_faults(data: bytes) -> list[str]:
    """Fault codes from the reply to service 03, 07 or 0A: a count, then two bytes for each code."""
    pairs = [data[i : i + 2] for i in range(1, len(data) - 1, 2)]
    return ["PCBU"[p[0] >> 6] + f"{int.from_bytes(p) & 0x3FFF:04X}" for p in pairs if any(p)]
