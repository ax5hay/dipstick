"""Readiness, on-board test results and the freeze frame, against published examples."""

import pytest

from dipstick.monitors import Monitor, freeze_frame, readiness
from dipstick.monitors import TestResult as Result
from dipstick.monitors import test_results as results


def ready(data):
    return {monitor.name: monitor.ready for monitor in readiness(bytes.fromhex(data))}


# The two examples of python-OBD tests/test_decoders.py test_status; the bit layout is in Wikipedia,
# "OBD-II PIDs", service 01 PID 01.
def test_spark_engine_with_everything_done():
    common = ["Misfire", "Fuel system", "Components"]
    spark = [
        "Catalyst",
        "Heated catalyst",
        "Evaporative system",
        "Secondary air",
        "Petrol particulate filter",
        "Oxygen sensor",
        "Oxygen sensor heater",
        "EGR and VVT",
    ]
    assert ready("8307FF00") == dict.fromkeys(common + spark, True)


def test_diesel_engine_with_tests_still_to_run():
    assert ready("00790303") == {"Misfire": False, "NMHC catalyst": False, "NOx aftertreatment": False}


def test_diesel_list_leaves_out_the_reserved_bits():
    assert list(ready("0008FF00")) == [
        "NMHC catalyst",
        "NOx aftertreatment",
        "Boost pressure",
        "Exhaust gas sensor",
        "Particulate filter",
        "EGR and VVT",
    ]


def test_short_readiness_reply_says_nothing():
    assert readiness(b"\x00\x07\xff") == []


# python-OBD tests/test_decoders.py test_monitor.
def test_one_result():
    [result] = results(bytes.fromhex("46" + "01010A0BB00BB00BB0"))
    assert result == Result(1, 1, pytest.approx(365, abs=0.1), result.low, result.high, "mV", True)
    assert result.low == result.high == result.value


def test_several_results_and_a_cut_off_one():
    payload = "46" + "01010A0BB00BB00BB0" + "010510004800000064" + "0185240096004BFFFF" + "ABCDEF"
    got = results(bytes.fromhex(payload))
    assert [(r.test, r.low, r.high, r.unit) for r in got[1:]] == [(5, 0, 100, "ms"), (0x85, 75, 65535, "")]
    assert [r.value for r in got[1:]] == [72, 150]


def test_a_result_outside_its_limits_failed():
    [result] = results(bytes.fromhex("46" + "0101 0B 0005 0001 0004"))
    assert not result.passed


def test_unknown_scaling_is_left_out():
    payload = "46" + "010100000100000002" + "01020B000100000002"
    assert [r.test for r in results(bytes.fromhex(payload))] == [2]


# Worked examples of the standard scalings: python-OBD tests/test_uas.py (after SAE J1979). For 05, 32, 85
# and 86 that file rounds loosely, so the value here is the published step times the raw number.
@pytest.mark.parametrize(
    ("scaling", "raw", "value", "unit"),
    [
        (0x01, "FFFF", 65535, ""),
        (0x02, "FFFF", 6553.5, ""),
        (0x03, "FFFF", 655.35, ""),
        (0x04, "FFFF", 65.535, ""),
        (0x05, "FFFF", 1.999, ""),
        (0x06, "FFFF", 19.988, ""),
        (0x07, "FFFF", 16383.75, "rpm"),
        (0x08, "03E7", 9.99, "km/h"),
        (0x09, "03E7", 999, "km/h"),
        (0x0A, "2004", 999.912, "mV"),
        (0x0B, "FFFF", 65.535, "V"),
        (0x0C, "FFFF", 655.35, "V"),
        (0x0D, "8000", 128, "mA"),
        (0x0E, "8000", 32.768, "A"),
        (0x0F, "FFFF", 655.35, "A"),
        (0x10, "EA60", 60000, "ms"),
        (0x11, "EA60", 6000000, "ms"),
        (0x12, "0E10", 3600, "s"),
        (0x13, "8000", 32768, "mΩ"),
        (0x14, "8000", 32768, "Ω"),
        (0x15, "8000", 32768, "kΩ"),
        (0x16, "00DC", -18, "°C"),
        (0x17, "FFFF", 655.35, "kPa"),
        (0x18, "FFFF", 766.7595, "kPa"),
        (0x19, "FFFF", 5177.265, "kPa"),
        (0x1A, "FFFF", 65535, "kPa"),
        (0x1B, "FFFF", 655350, "kPa"),
        (0x1C, "8CA0", 360, "°"),
        (0x1D, "FFFF", 32767.5, "°"),
        (0x1E, "8013", 1, ""),
        (0x1F, "0126", 14.7, ""),
        (0x20, "FFFF", 255.993, ""),
        (0x21, "8000", 32768, "mHz"),
        (0x22, "8000", 32768, "Hz"),
        (0x23, "8000", 32768, "kHz"),
        (0x24, "FFFF", 65535, ""),
        (0x25, "FFFF", 65535, "km"),
        (0x26, "FFFF", 6553.5, "mV/ms"),
        (0x27, "FFFF", 655.35, "g/s"),
        (0x28, "FFFF", 65535, "g/s"),
        (0x29, "0004", 1, "Pa/s"),
        (0x2A, "FFFF", 65.535, "kg/h"),
        (0x2B, "FFFF", 65535, ""),
        (0x2C, "FFFF", 655.35, "g"),
        (0x2D, "FFFF", 655.35, "mg"),
        (0x2F, "2710", 100, "%"),
        (0x30, "FFFF", 100.0064, "%"),
        (0x31, "FFFF", 65.535, "L"),
        (0x32, "0011", 0.000519, "in"),
        (0x33, "E5BE", 14.36, ""),
        (0x34, "0E10", 3600, "min"),
        (0x35, "EA60", 600000, "ms"),
        (0x36, "FFFF", 655.35, "g"),
        (0x37, "FFFF", 6553.5, "g"),
        (0x38, "FFFF", 65535, "g"),
        (0x39, "58F0", -100, "%"),
        (0x3A, "FFFF", 65.535, "g"),
        (0x3B, "FFFF", 6.5535, "g"),
        (0x3C, "EA60", 6000, "µs"),
        (0x3D, "FFFF", 655.35, "mA"),
        (0x3E, "8000", 1.9999, "mm²"),
        (0x3F, "FFFF", 655.35, "L"),
        (0x40, "FFFF", 65535, "ppm"),
        (0x41, "FFFF", 655.35, "µA"),
        (0x81, "8000", -32768, ""),
        (0x82, "FFFF", -0.1, ""),
        (0x83, "FFFF", -0.01, ""),
        (0x84, "8000", -32.768, ""),
        (0x85, "7FFF", 0.999, ""),
        (0x86, "8000", -9.994, ""),
        (0x87, "FFFF", -1, "ppm"),
        (0x8A, "7FFF", 3997.574, "mV"),
        (0x8B, "8000", -32.768, "V"),
        (0x8C, "8000", -327.68, "V"),
        (0x8D, "8000", -128, "mA"),
        (0x8E, "8000", -32.768, "A"),
        (0x90, "FFFF", -1, "ms"),
        (0x96, "8000", -3276.8, "°C"),
        (0x99, "8000", -3276.8, "kPa"),
        (0x9C, "8000", -327.68, "°"),
        (0x9D, "8000", -16384, "°"),
        (0xA8, "8000", -32768, "g/s"),
        (0xA9, "8000", -8192, "Pa/s"),
        (0xAD, "8000", -327.68, "mg"),
        (0xAE, "8000", -3276.8, "mg"),
        (0xAF, "8000", -327.68, "%"),
        (0xB0, "7FFF", 100.004884, "%"),
        (0xB1, "7FFF", 65534, "mV/s"),
        (0xFC, "8000", -327.68, "kPa"),
        (0xFD, "8000", -32.768, "kPa"),
        (0xFE, "8000", -8192, "Pa"),
    ],
)
def test_scaling(scaling, raw, value, unit):
    [result] = results(bytes.fromhex(f"46 01 01 {scaling:02X} {raw} {raw} {raw}"))
    assert result.value == pytest.approx(value, rel=1e-3)
    assert result.unit == unit


def asking(answers):
    return lambda command: {
        ecu: bytes.fromhex(said[command]) for ecu, said in answers.items() if command in said
    }


# Service 02 takes the PIDs of service 01 plus a frame number (Wikipedia, "Service 02"); PID 02 is the
# code that stored it, decoded as in service 03. 1F40 is 2000 rpm and 7B is 83 °C by the PID formulas.
def test_freeze_frame():
    answers = {
        "020200": "420200" + "0171",
        "020000": "420000" + "48180000",  # PIDs 02, 05, 0C, 0D
        "020500": "420500" + "7B",
        "020C00": "420C00" + "1F40",
        "020D00": "420D00" + "32",
    }
    code, readings = freeze_frame(asking({"7E8": answers}))
    assert code == "P0171"
    assert [(r.name, r.value) for r in readings] == [
        ("Coolant temperature", 83),
        ("Engine speed", 2000),
        ("Road speed", 50),
    ]


def test_freeze_frame_readings_come_from_the_computer_that_stored_the_code():
    engine = {"020200": "4202000171", "020000": "42000008000000", "020500": "4205007B"}
    other = {"020200": "4202000000", "020000": "42000008000000", "020500": "420500FF"}
    _, readings = freeze_frame(asking({"7E8": other, "7E9": engine}))
    assert [r.value for r in readings] == [83]


@pytest.mark.parametrize("answers", [{}, {"7E8": {"020200": "4202000000"}}])
def test_no_freeze_frame(answers):
    assert freeze_frame(asking(answers)) is None


def test_monitor_is_a_plain_value():
    assert Monitor("Misfire", True) == Monitor("Misfire", True)
