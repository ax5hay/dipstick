"""What is known about particular cars, kept as data rather than code.

The data is OBDb's (see ``cars_data/obdb``). Only its readings asked with service 22 are used, and only
those that can be asked of one computer without changing anything. The rest is left out here, so that
nothing the adapter would refuse ever reaches a check-up.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dipstick.elm import Address
from dipstick.safety import ForbiddenCommand, check

DATA = Path(__file__).parent / "cars_data"

type Decoded = float | str | None

# Files are named after OBDb's repositories, "Make" or "Make-Model", and some makes have two words.
_TWO_WORD_MAKES = ("Alfa-Romeo", "Aston-Martin", "Land-Rover", "Mercedes-Benz", "Rolls-Royce")
_EVERYONE = ("7DF", "18DB33F1")  # asks all computers at once, so no one computer answers
_PRIVATE = ("F190", "F18C")  # the VIN and serial number are asked for only when the person says so

_ROLES = {
    "abs": "Brakes",
    "airbag": "Airbags",
    "allWheelDrive": "Four-wheel drive",
    "battery": "Battery",
    "bodyControl": "Body",
    "charger": "Charger",
    "cluster": "Instruments",
    "dcdcConverter": "Voltage converter",
    "door": "Doors",
    "driverAssistance": "Driver assistance",
    "engine": "Engine",
    "gateway": "Gateway",
    "hvac": "Climate",
    "hybridControl": "Hybrid system",
    "infotainment": "Infotainment",
    "keyless": "Keyless entry",
    "lighting": "Lights",
    "motor": "Electric motor",
    "parkingAssist": "Parking aid",
    "seat": "Seats",
    "steering": "Steering",
    "suspension": "Suspension",
    "telematics": "Telematics",
    "transmission": "Gearbox",
    "tpms": "Tyres",
    "vehicleControl": "Vehicle control",
}

# Their words for units, in the short form used everywhere else. A word not here is shown as it is.
_UNITS = {
    **dict.fromkeys(("scalar", "normal", "unknown", "hex", "ascii"), ""),
    **dict.fromkeys(("offon", "onoff", "noyes", "yesno"), ""),
    "ampereHours": "Ah",
    "amps": "A",
    "bars": "bar",
    "celsius": "°C",
    "centimeters": "cm",
    "coulombs": "C",
    "degrees": "°",
    "fahrenheit": "°F",
    "feet": "ft",
    "framesPerSecond": "fps",
    "gallons": "gal",
    "gallonsPerHour": "gal/h",
    "gigahertz": "GHz",
    "gramsPerLiter": "g/L",
    "gramsPerSecond": "g/s",
    "gravity": "g",
    "hertz": "Hz",
    "hours": "h",
    "inches": "in",
    "inchPound": "lb·in",
    "joules": "J",
    "kelvin": "K",
    "kiloampereHours": "kAh",
    "kiloamps": "kA",
    "kilogramsPerHour": "kg/h",
    "kilohertz": "kHz",
    "kilojoules": "kJ",
    "kilometers": "km",
    "kilometersPerHour": "km/h",
    "kiloohms": "kΩ",
    "kilopascal": "kPa",
    "kilovolts": "kV",
    "kilowattHours": "kWh",
    "kilowattHoursPer100Kilometers": "kWh/100 km",
    "kilowattHoursPer100Miles": "kWh/100 mi",
    "kilowatts": "kW",
    "liters": "L",
    "litersPerHour": "L/h",
    "megahertz": "MHz",
    "megaohms": "MΩ",
    "meters": "m",
    "metersPerSecond": "m/s",
    "metersPerSecondSquared": "m/s²",
    "microhertz": "µHz",
    "microohms": "µΩ",
    "miles": "mi",
    "milesPerHour": "mph",
    "milesPerKilowattHour": "mi/kWh",
    "milliampereHours": "mAh",
    "milliamps": "mA",
    "milligramsPerDeciliter": "mg/dL",
    "milligramsPerStroke": "mg/stroke",
    "millihertz": "mHz",
    "millimeters": "mm",
    "milliohms": "mΩ",
    "milliseconds": "ms",
    "millivolts": "mV",
    "milliwatts": "mW",
    "minutes": "min",
    "nanohertz": "nHz",
    "newtonMeters": "Nm",
    "ohms": "Ω",
    "percent": "%",
    "poundFoot": "lb·ft",
    "psi": "psi",
    "radians": "rad",
    "rpm": "rpm",
    "seconds": "s",
    "terahertz": "THz",
    "volts": "V",
    "watts": "W",
    "yards": "yd",
}
# What a 0 and a 1 mean for flags. Their "onoff" and "yesno" are not documented, so those stay numbers.
_FLAGS = {"offon": ("off", "on"), "noyes": ("no", "yes")}


class ProfileError(ValueError):
    """There is no profile for that car, or its file cannot be read."""


@dataclass(frozen=True)
class Signal:
    name: str
    group: str
    unit: str
    decode: Callable[[bytes], Decoded]
    """Takes what follows the item number in the reply. None if it holds no valid value."""


@dataclass(frozen=True)
class Question:
    address: Address
    command: str
    signals: tuple[Signal, ...]


@dataclass(frozen=True)
class Profile:
    make: str
    model: str
    """Empty if only what the make's cars share is known."""
    computers: dict[str, str]
    """What each computer is for, by the address it is asked on."""
    questions: tuple[Question, ...]


# One way of reading a reply: the file's own description, to tell two ways apart, and the question.
type _Ways = list[tuple[str, Question]]
type _Key = tuple[Address, str]


def makes() -> list[str]:
    return sorted({make for make, _ in _shelf()})


def models(make: str) -> list[str]:
    return sorted(model for known, model in _shelf() if model and _plain(known) == _plain(make))


def load(make: str, model: str | None, year: int | None) -> Profile:
    """What the make's cars share, with what is known about the model on top, for that year."""
    files = {(_plain(a), _plain(b)): (a, b, path) for (a, b), path in _shelf().items()}
    shared = files.get((_plain(make), ""))
    own = files.get((_plain(make), _plain(model))) if model else None
    best = own or shared
    if best is None:
        raise ProfileError(f"there is no profile for {make} {model or ''}".rstrip())

    ways: dict[_Key, _Ways] = {}
    computers: dict[str, str] = {}
    for found in (shared, own):
        if found:
            more_ways, more_computers = _read(found[2], year)
            ways |= more_ways
            computers |= more_computers
    # Without the year, a question that different years answer differently cannot be read, so is not asked.
    questions = tuple(
        same[-1][1] for same in ways.values() if year is not None or len({spec for spec, _ in same}) == 1
    )
    return Profile(best[0], own[1] if own else "", computers, questions)


def _shelf() -> dict[tuple[str, str], Path]:
    files = {}
    for path in sorted((DATA / "obdb").glob("*.json")):
        if path.stem == "sources":
            continue
        name = path.stem
        make = next((two for two in _TWO_WORD_MAKES if name.startswith(two)), name.split("-")[0])
        files[make, name[len(make) + 1 :]] = path
    return files


def _plain(name: str) -> str:
    return name.strip().casefold().replace(" ", "-")


def _read(path: Path, year: int | None) -> tuple[dict[_Key, _Ways], dict[str, str]]:
    ways: dict[_Key, _Ways] = {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        for entry in data["commands"]:
            item = entry["cmd"].get("22")
            address = _address(entry)
            if item is None or address is None or not _in_year(entry.get("filter"), year):
                continue
            command = f"22{item}".upper()
            if not _askable(entry, address, command):
                continue
            signals = tuple(_signal(spec) for spec in entry["signals"] if not spec.get("hidden"))
            spec = json.dumps(entry["signals"], sort_keys=True)
            ways.setdefault((address, command), []).append((spec, Question(address, command, signals)))
        computers = {
            address.request: _ROLES[entry["type"]]
            for entry in data.get("ecu", [])
            if entry["type"] in _ROLES
            and _in_year(entry.get("filter"), year)
            and (address := _address(entry))
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ProfileError(f"{path.name} is damaged: {error!r}") from error
    return ways, computers


def _address(entry: dict[str, Any]) -> Address | None:
    header, reply = entry["hdr"].upper(), entry.get("rax", "").upper()
    if len(header) == 3:
        return Address(header, reply or f"{int(header, 16) + 8:03X}")
    if len(header) != 4:
        return None
    # A 29-bit address: priority, then the header ("DA" and the computer's number), then who is asking.
    priority = entry.get("pri", "18")
    if len(reply) <= 2:
        reply = "DAF1" + (reply or header[2:])
    if len(reply) == 6:
        reply = priority + reply
    return Address((priority + header + entry.get("tst", "F1")).upper(), reply.upper())


def _askable(entry: dict[str, Any], address: Address, command: str) -> bool:
    # An extended address is not something the adapter is set up for, "din" needs a session change, and
    # the K-line protocols have no computers to ask one by one.
    if "eax" in entry or "din" in entry or entry.get("proto", "").startswith(("9141", "14230")):
        return False
    if address.request in _EVERYONE or command[2:] in _PRIVATE or len(command) != 6:
        return False
    needed = [command, f"ATSH{address.request[-6:]}", f"ATCRA{address.reply}"]
    if len(address.request) == 8:
        needed.append(f"ATCP{address.request[:2]}")
    try:
        for message in needed:
            check(message)
    except ForbiddenCommand:
        return False
    return True


def _in_year(limits: dict[str, Any] | None, year: int | None) -> bool:
    """OBDb's year filter. A "to" below "from" means up to "to", and again from "from" on."""
    if not limits or year is None:
        return True
    start, end = limits.get("from"), limits.get("to")
    if year in limits.get("years", ()):
        return True
    if start is not None and end is not None:
        return bool(start <= year <= end if start < end else year >= start or year <= end)
    if end is not None:
        return bool(year <= end)
    return bool(start is not None and year >= start)


def _signal(spec: dict[str, Any]) -> Signal:
    fmt = spec["fmt"]
    unit = fmt.get("unit", "")
    return Signal(spec["name"], spec.get("path") or "Other", _UNITS.get(unit, unit), _decoder(fmt))


def _decoder(fmt: dict[str, Any]) -> Callable[[bytes], Decoded]:
    start, length = int(fmt.get("bix", 0)), int(fmt["len"])
    multiply, divide, add = fmt.get("mul", 1), fmt.get("div", 1), fmt.get("add", 0)
    if start < 0 or length < 1 or not divide:
        raise ValueError(f"a value that cannot be read: {fmt}")
    # OBDb's format: the lowest is 0 unless the file says, and limits that make no range do not count.
    # The limits are often rounded, so within half a step of one is within it.
    low, high = fmt.get("min", 0), fmt.get("max")
    slack = abs(multiply / divide) / 2
    lowest, highest = float("-inf"), float("inf")
    if high is not None and high > low:
        lowest, highest = low - slack, high + slack
    empty_below, empty_above = fmt.get("nullmin"), fmt.get("nullmax")
    labels, unit = fmt.get("map"), fmt.get("unit", "")

    def decode(data: bytes) -> Decoded:
        end = start + length
        if end > len(data) * 8:
            return None
        if fmt.get("blsb") and length > 8:  # the lowest byte comes first
            first, after = start // 8, start // 8 + (length + 7) // 8
            data = data[:first] + data[first:after][::-1] + data[after:]
        raw = int.from_bytes(data) >> (len(data) * 8 - end) & ((1 << length) - 1)
        if labels is not None:
            label = labels.get(str(raw))
            if isinstance(label, dict):
                label = label.get("description") or label.get("value")
            return None if label is None else str(label)
        if unit == "hex":
            return f"{raw:0{(length + 3) // 4}X}"
        if unit == "ascii":
            text = raw.to_bytes((length + 7) // 8).strip(b"\0 ")
            return text.decode("ascii") if text and all(0x20 <= byte < 0x7F for byte in text) else None
        if fmt.get("sign") and raw >> (length - 1):
            raw -= 1 << length
        value = raw * multiply / divide + add
        if not lowest <= value <= highest:
            return None
        if (empty_below is not None and value <= empty_below) or (
            empty_above is not None and value >= empty_above
        ):
            return None
        if unit in _FLAGS and value in (0, 1):
            return _FLAGS[unit][int(value)]
        rounded = float(round(value, 4))
        return int(rounded) if rounded.is_integer() else rounded

    return decode
