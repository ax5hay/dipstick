"""Decoding, checked against worked examples of the SAE J1979 formulas."""

import pytest

from dipstick.pids import decode, decode_faults, supported_pids


def values(pid, data):
    return [(r.name, r.value, r.unit) for r in decode(pid, bytes.fromhex(data))]


@pytest.mark.parametrize(
    ("pid", "data", "value", "unit"),
    [
        (0x04, "80", 50.2, "%"),
        (0x05, "7B", 83, "°C"),
        (0x05, "00", -40, "°C"),
        (0x0B, "65", 101, "kPa"),
        (0x0C, "0C80", 800, "rpm"),
        (0x0D, "3C", 60, "km/h"),
        (0x10, "0500", 12.8, "g/s"),
        (0x22, "0064", 7.9, "kPa"),
        (0x23, "0BB8", 30000, "kPa"),
        (0x2D, "80", 0, "%"),
        (0x42, "3840", 14.4, "V"),
        (0x5D, "6900", 0, "°"),
        (0x5E, "0014", 1, "L/h"),
        (0x62, "87", 10, "%"),
        (0x63, "0104", 260, "Nm"),
        (0xA6, "0003D090", 25000, "km"),
    ],
)
def test_formula(pid, data, value, unit):
    [(_, got, got_unit)] = values(pid, data)
    assert got == pytest.approx(value, abs=0.05)
    assert got_unit == unit


def test_check_engine_light_and_fault_count_share_a_byte():
    assert values(0x01, "83076504")[:2] == [("Check engine light", "on", ""), ("Stored fault count", 3, "")]
    assert values(0x01, "00076504")[:2] == [("Check engine light", "off", ""), ("Stored fault count", 0, "")]


def test_fuel_type_diesel():
    assert values(0x51, "04") == [("Fuel type", "Diesel", "")]


def test_exhaust_temperatures_report_only_the_sensors_that_exist():
    # Bits 0 and 2 set: sensors 1 and 3. The other bytes are filler and must not become readings.
    assert values(0x78, "05" + "0BB8" + "FFFF" + "0898" + "FFFF") == [
        ("Exhaust temperature 1", 260.0, "°C"),
        ("Exhaust temperature 3", 180.0, "°C"),
    ]


def test_unknown_pid_decodes_to_nothing():
    assert decode(0x7A, bytes(7)) == []


def test_short_data_decodes_to_nothing():
    assert decode(0x0C, b"\x0c") == []


def test_supported_bitmap():
    assert supported_pids(0x00, bytes.fromhex("80000001")) == [0x01, 0x20]
    assert supported_pids(0x20, bytes.fromhex("40000000")) == [0x22]


def test_fault_codes():
    assert decode_faults(bytes.fromhex("02" + "0401" + "C158")) == ["P0401", "U0158"]
    assert decode_faults(bytes.fromhex("00")) == []


def test_fault_codes_ignore_empty_slots():
    assert decode_faults(bytes.fromhex("02" + "0401" + "0000")) == ["P0401"]


def test_sensor_temperatures_have_no_floating_point_dust():
    assert values(0x78, "01" + "0539" + "0000" * 3) == [("Exhaust temperature 1", 93.7, "°C")]


# Worked examples: A = "Wikipedia" (OBD-II PIDs, service 01 table: the formula and its stated limits),
# B = python-OBD tests/test_decoders.py. Both restate SAE J1979.
@pytest.mark.parametrize(
    ("pid", "data", "name", "value", "unit"),
    [
        (0x06, "00", "Short term fuel trim, bank 1", -100, "%"),  # B test_percent_centered
        (0x07, "80", "Long term fuel trim, bank 1", 0, "%"),  # B test_percent_centered
        (0x08, "FF", "Short term fuel trim, bank 2", 99.2, "%"),  # B test_percent_centered
        (0x09, "00", "Long term fuel trim, bank 2", -100, "%"),  # B test_percent_centered
        (0x0A, "80", "Fuel pressure", 384, "kPa"),  # B test_fuel_pressure
        (0x0E, "00", "Ignition timing advance", -64, "°"),  # B test_timing_advance
        (0x0E, "FF", "Ignition timing advance", 63.5, "°"),  # B test_timing_advance
        (0x2E, "FF", "Evaporative purge commanded", 100, "%"),  # B test_percent
        (0x32, "8000", "Evaporative system pressure", -8192, "Pa"),  # A, lower limit (two's complement)
        (0x32, "7FFF", "Evaporative system pressure", 8191.75, "Pa"),  # A, upper limit
        (0x3C, "0000", "Catalyst temperature, bank 1 sensor 1", -40, "°C"),  # A, lower limit
        (0x3D, "FFFF", "Catalyst temperature, bank 2 sensor 1", 6513.5, "°C"),  # A, upper limit
        (0x3E, "0190", "Catalyst temperature, bank 1 sensor 2", 0, "°C"),  # python-OBD test_uas test_16
        (0x3F, "0190", "Catalyst temperature, bank 2 sensor 2", 0, "°C"),  # python-OBD test_uas test_16
        (0x44, "8000", "Air-fuel ratio commanded", 1, "λ"),  # A, 2/65536 per step, below 2
        (0x47, "FF", "Throttle position B", 100, "%"),  # B test_percent
        (0x48, "00", "Throttle position C", 0, "%"),  # B test_percent
        (0x4B, "FF", "Accelerator pedal F", 100, "%"),  # B test_percent
        (0x52, "FF", "Ethanol in fuel", 100, "%"),  # B test_percent
        (0x5B, "FF", "Hybrid battery charge", 100, "%"),  # B test_percent
    ],
)
def test_extra_formula(pid, data, name, value, unit):
    [(got_name, got, got_unit)] = values(pid, data)
    assert (got_name, got_unit) == (name, unit)
    assert got == pytest.approx(value, abs=0.05)


@pytest.mark.parametrize("pid", range(0x14, 0x1C))
def test_oxygen_sensor_gives_voltage_and_fuel_trim(pid):
    # Voltage FF is 1.275 V (python-OBD test_sensor_voltage); trim 80 is 0 % (test_percent_centered).
    number = pid - 0x13
    assert values(pid, "FF80") == [
        (f"Oxygen sensor {number} voltage", 1.275, "V"),
        (f"Oxygen sensor {number} fuel trim", 0, "%"),
    ]


def test_oxygen_sensor_not_used_for_trim_gives_only_its_voltage():
    # Wikipedia: "if B==$FF, sensor is not used in trim calculation".
    assert values(0x14, "00FF") == [("Oxygen sensor 1 voltage", 0, "V")]


@pytest.mark.parametrize("pid", range(0x24, 0x2C))
def test_wide_band_oxygen_sensor_voltage(pid):
    # CD 8000 is 4 V (python-OBD test_sensor_voltage_big); AB 8000 is a ratio of 1 (Wikipedia, 2/65536).
    number = pid - 0x23
    assert values(pid, "80008000") == [
        (f"Oxygen sensor {number} air-fuel ratio", 1, "λ"),
        (f"Oxygen sensor {number} voltage", 4, "V"),
    ]


@pytest.mark.parametrize("pid", range(0x34, 0x3C))
def test_wide_band_oxygen_sensor_current(pid):
    # CD 8000 is 0 mA (python-OBD test_current_centered); AB 8000 is a ratio of 1 (Wikipedia, 2/65536).
    number = pid - 0x33
    assert values(pid, "80008000") == [
        (f"Oxygen sensor {number} air-fuel ratio", 1, "λ"),
        (f"Oxygen sensor {number} current", 0, "mA"),
    ]


@pytest.mark.parametrize("pid", [0x14, 0x24, 0x34])
def test_short_oxygen_sensor_reply_decodes_to_nothing(pid):
    assert decode(pid, b"\x80") == []
