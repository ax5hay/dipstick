"""A whole scan, start to finish."""

import json

from dipstick.safety import check
from dipstick.scan import run_scan
from dipstick.simulator import CLONE_REFUSES, VIN


def named(scan):
    return {r.name: r for ecu in scan.ecus.values() for r in ecu.readings}


def test_reads_everything_the_car_offers(connect):
    scan = run_scan(connect())
    readings = named(scan)
    assert readings["Engine speed"].value == 800
    assert readings["Fuel type"].value == "Diesel"
    assert readings["Fuel rail pressure"].value == 30000
    assert readings["Exhaust temperature 1"].value == 180.0
    assert scan.ended_early is None


def test_asks_only_for_pids_the_car_said_it_supports(connect):
    adapter = connect()
    run_scan(adapter)
    asked = {int(c[2:], 16) for c in adapter.transport.elm.received if c.startswith("01")}
    ecus = adapter.transport.elm.ecus.values()
    offered = {pid for ecu in ecus for pid in ecu}
    assert asked - set(range(0, 0x100, 0x20)) <= offered


def test_follows_the_support_maps_past_the_first_page(connect):
    assert "Fuel rate" in named(run_scan(connect()))  # PID 5E, on the third page


def test_keeps_the_raw_bytes_of_what_it_cannot_decode(connect):
    engine = run_scan(connect()).ecus["7E8"]
    assert engine.undecoded == {0x7A: "01001200000000"}


def test_reads_fault_codes(connect):
    scan = run_scan(connect(stored=("P0401",), pending=("P2002",)))
    assert scan.faults == {"stored": ["P0401"], "pending": ["P2002"], "permanent": []}


def test_the_vin_is_not_even_requested_unless_asked_for(connect):
    adapter = connect()
    scan = run_scan(adapter)
    assert "0902" not in adapter.transport.elm.received
    assert scan.vin is None
    assert VIN not in json.dumps(scan.to_dict())
    assert VIN.encode().hex().upper()[6:20] not in json.dumps(scan.to_dict())


def test_the_vin_is_read_when_asked_for(connect):
    assert run_scan(connect(), include_vin=True).vin == VIN


def test_the_same_scan_works_on_a_cheap_clone(connect):
    clone = run_scan(connect(refuses=CLONE_REFUSES, garbles={"0105": 1}, silent={"010B": 1}))
    assert named(clone).keys() == named(run_scan(connect())).keys()


def test_one_stubborn_pid_does_not_end_the_scan(connect):
    scan = run_scan(connect(garbles={"0105": 99}))
    assert "Coolant temperature" not in named(scan)
    assert "Engine speed" in named(scan)
    assert any("0105" in note for note in scan.notes)


def test_a_dropped_link_keeps_what_was_read(connect):
    scan = run_scan(connect(drops_after=25))
    assert scan.ended_early
    assert named(scan)


def test_a_failed_fault_read_is_unknown_not_clean(connect):
    scan = run_scan(connect(garbles={"03": 99}))
    assert scan.faults["stored"] is None


def test_no_reply_to_a_fault_read_is_unknown_not_clean(connect):
    scan = run_scan(connect(unsupported={"0A"}))
    assert scan.faults["permanent"] is None


def test_every_command_a_scan_sends_is_read_only(connect):
    adapter = connect()
    run_scan(adapter, include_vin=True, measure_speed=True)
    assert [check(c) for c in adapter.transport.elm.received] == adapter.transport.elm.received


def test_speed_is_measured_when_asked(connect):
    assert run_scan(connect()).reads_per_second is None
    assert run_scan(connect(), measure_speed=True).reads_per_second > 0


def test_a_scan_survives_the_trip_to_json(connect):
    data = json.loads(json.dumps(run_scan(connect(), simulated=True).to_dict()))
    assert data["schema"] == 1
    assert data["simulated"] is True
    assert data["ecus"]["7E8"]["readings"][0].keys() == {"pid", "name", "value", "unit", "raw"}
    assert data["transcript"]


def test_works_with_29_bit_addresses(connect):
    scan = run_scan(connect(protocol="7"))
    assert scan.adapter.protocol == "CAN, 29-bit, 500 kbit/s"
    assert named(scan)["Engine speed"].value == 800


def test_progress_ends_at_the_total(connect):
    steps_seen = []
    run_scan(connect(), on_progress=lambda done, total, label: steps_seen.append((done, total)))
    assert steps_seen[-1][0] == steps_seen[-1][1]
