"""The live view: keep reading, keep going when the link drops, and stay on this computer."""

import json
import socket
import threading
import urllib.error
import urllib.request

import pytest

from dipstick.elm import Adapter
from dipstick.garage import DemoDriver, LiveCar
from dipstick.live import Live, serve
from dipstick.simulator import Loopback, Quirks, SimulatedElm


def running(live, until, seconds=5):
    """Run the reader until a condition holds, then stop it."""
    thread = threading.Thread(target=live.run, daemon=True)
    thread.start()
    try:
        assert live.wait_for(until, seconds), live.snapshot()["status"]
    finally:
        live.stop()
        thread.join(timeout=5)
    return live.snapshot()


def simulated(**quirks):
    return lambda: Adapter(Loopback(SimulatedElm(Quirks(**quirks))))


def test_reads_every_decoded_value_the_car_offers():
    state = running(Live(simulated()), lambda s: "Odometer" in s["readings"] or len(s["readings"]) >= 32)
    assert state["readings"]["Engine speed"]["value"] == 800
    assert state["readings"]["Fuel type"]["value"] == "Diesel"
    assert state["readings"]["Exhaust temperature 1"]["unit"] == "°C"


def test_fault_codes_are_part_of_it():
    state = running(Live(simulated(stored=("P0401",))), lambda s: s["faults"]["stored"])
    assert state["faults"]["stored"] == ["P0401"]


def test_a_dropped_link_is_picked_up_again():
    links = [simulated(drops_after=40), simulated()]
    live = Live(lambda: links.pop(0)(), retry_after=0)
    running(live, lambda s: not links and s["status"] == "live" and len(s["readings"]) > 20)


def test_numbers_keep_a_history_and_words_do_not():
    state = running(Live(simulated()), lambda s: len(s["history"].get("Engine speed", [])) > 5)
    assert state["history"]["Engine speed"][0][1] == 800
    assert "Fuel type" not in state["history"]


def test_everything_read_is_recorded(tmp_path):
    record = tmp_path / "live.jsonl"
    running(Live(simulated(), record=record), lambda s: "Fuel rate" in s["readings"])
    rows = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert any(name == "Engine speed" and value == 800 for _, name, value, _ in rows)


def test_the_simulated_warm_up_moves():
    car = LiveCar("diesel", Quirks(), clock=iter(range(0, 100000, 60)).__next__)
    first, later = car.reply("0105"), [car.reply("0105") for _ in range(8)][-1]
    assert first != later


def test_fault_codes_are_recorded_too(tmp_path):
    record = tmp_path / "live.jsonl"
    running(Live(simulated(stored=("P0401",)), record=record), lambda s: "Fuel rate" in s["readings"])
    rows = [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines()]
    assert ["Fault codes", "P0401", ""] in [row[1:] for row in rows]


def test_a_failed_fault_read_is_not_recorded_as_none_found(tmp_path):
    record = tmp_path / "live.jsonl"
    running(Live(simulated(garbles={"03": 9999}), record=record), lambda s: "Fuel rate" in s["readings"])
    assert "Fault codes" not in record.read_text(encoding="utf-8")


@pytest.fixture
def recordings(tmp_path):
    (tmp_path / "live-2026-01-02T030405.jsonl").write_text(
        '[1.0, "Engine speed", 800, "rpm"]\n', encoding="utf-8"
    )
    (tmp_path / "2026-01-02T030405.json").write_text("{}", encoding="utf-8")  # a scan, not a recording
    return tmp_path


@pytest.fixture
def site(recordings):
    car = LiveCar("diesel")
    live = Live(lambda: Adapter(Loopback(car)))
    server = serve(live, port=0, recordings=recordings)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    threading.Thread(target=live.run, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    live.stop()
    server.shutdown()
    server.server_close()


def get(url, **headers):
    """Status, content type and body, for refusals as well."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers)) as reply:
            return reply.status, reply.headers["Content-Type"], reply.read()
    except urllib.error.HTTPError as error:
        with error:
            return error.code, "", b""


def test_serves_the_page_and_its_parts(site):
    status, kind, page = get(site)
    assert (status, kind) == (200, "text/html; charset=utf-8")
    assert b"dipstick" in page
    for name, expected in (("app.js", "text/javascript"), ("style.css", "text/css")):
        status, kind, _ = get(f"{site}/{name}")
        assert (status, kind.split(";")[0]) == (200, expected)


def test_streams_the_readings(site):
    with urllib.request.urlopen(site + "/events") as stream:
        assert stream.headers["Content-Type"] == "text/event-stream"
        assert "readings" in json.loads(stream.readline().removeprefix(b"data: "))


def test_lists_and_serves_recordings_only(site):
    names = json.loads(get(site + "/recordings")[2])
    assert names == ["live-2026-01-02T030405.jsonl"]
    assert b"Engine speed" in get(f"{site}/recordings/{names[0]}")[2]
    assert get(site + "/recordings/2026-01-02T030405.json")[0] == 404


@pytest.mark.parametrize("path", ["/../live.py", "/%2e%2e/live.py", "/recordings/../../live.py", "/nothing"])
def test_serves_nothing_else(site, path):
    assert get(site + path)[0] == 404


def test_answers_only_to_this_computer(site):
    for path in ("/", "/events", "/recordings"):
        assert get(site + path, Host="evil.example")[0] == 403


def post(url, body, **headers):
    request = urllib.request.Request(url, json.dumps(body).encode(), {"X-Dipstick": "1"} | headers)
    try:
        with urllib.request.urlopen(request) as reply:
            return reply.status
    except urllib.error.HTTPError as error:
        with error:
            return error.code


@pytest.fixture
def watched(tmp_path):
    """A simulated car being watched, with someone who does what the check-up asks."""
    lives = []

    def start(car="petrol", obeys=True, **quirks):
        simulated = LiveCar(car, Quirks(**quirks))
        live = Live(
            lambda: Adapter(Loopback(simulated)),
            simulated=True,
            folder=tmp_path,
            retry_after=0,
            driver=DemoDriver(simulated) if obeys else None,
            hold=0,
        )
        thread = threading.Thread(target=live.run, daemon=True)
        thread.start()
        lives.append((live, thread))
        assert live.wait_for(lambda s: s["status"] == "live", 5)
        return live, simulated

    yield start
    for live, thread in lives:
        live.stop()
        thread.join(timeout=5)
        assert not thread.is_alive()


def status(live):
    return (live.snapshot()["checkup"] or {}).get("status")


def test_a_checkup_runs_on_the_connection_that_is_open(watched, tmp_path):
    live, _ = watched()
    live.checkup.start(deep=True)
    assert live.wait_for(lambda s: s["checkup"] and s["checkup"]["status"] == "done", 20)
    result = live.checkup.result
    assert result["ended_early"] is None
    assert set(result["phases"]) == {"idle", "fast"}
    assert [c["address"]["request"] for c in result["computers"]] == ["710", "751", "7B0", "7E0", "7E1"]
    [saved] = tmp_path.glob("checkup-*.json")
    assert json.loads(saved.read_text(encoding="utf-8"))["schema"] == 2
    seen = live.snapshot()["readings"]["Engine speed"]["at"]
    assert live.wait_for(lambda s: s["readings"]["Engine speed"]["at"] > seen, 5)  # and watching goes on


def test_it_shows_the_engine_speed_while_it_waits_for_the_person(watched):
    live, car = watched(obeys=False)
    car.pace = "off"
    live.checkup.start()
    assert live.wait_for(lambda s: s["checkup"]["status"] == "asking", 20)
    asked = live.snapshot()["checkup"]
    assert "Start the engine" in asked["request"]
    assert asked["rpm"] == [400, 1500]
    car.pace = "idle"  # nothing is pressed: it sees the engine start
    assert live.wait_for(lambda s: "accelerator" in (s["checkup"].get("request") or ""), 10)
    assert live.wait_for(lambda s: 800 < s["readings"]["Engine speed"]["value"] < 1000, 5)


def test_what_needs_a_person_can_be_skipped(watched):
    live, car = watched(obeys=False)
    car.pace = "off"
    live.checkup.start()
    for wanted in ("Start the engine", "accelerator"):
        assert live.wait_for(lambda s, w=wanted: w in (s["checkup"].get("request") or ""), 20)
        live.checkup.skip()
    assert live.wait_for(lambda s: s["checkup"]["status"] == "done", 20)
    assert live.checkup.result["phases"] == {}
    assert sum("skipped" in line for line in live.checkup.result["missing"]) == 2


def test_stopping_keeps_what_was_found_and_goes_on_watching(watched):
    live, car = watched(obeys=False)
    car.pace = "off"
    live.checkup.start()
    assert live.wait_for(lambda s: s["checkup"]["status"] == "asking", 20)
    live.checkup.stop()
    assert live.wait_for(lambda s: s["checkup"]["status"] == "done", 5)
    assert live.checkup.result["ended_early"] == "It was stopped before the end."
    assert live.checkup.result["computers"]
    seen = live.snapshot()["readings"]["Engine speed"]["at"]
    assert live.wait_for(lambda s: s["readings"]["Engine speed"]["at"] > seen, 5)


def test_a_dropped_link_does_not_lose_the_checkup(tmp_path):
    first, second = LiveCar("petrol", Quirks(drops_after=150)), LiveCar("petrol", Quirks())
    cars = [first, second]
    live = Live(
        lambda: Adapter(Loopback(cars.pop(0))),
        simulated=True,
        retry_after=0,
        driver=DemoDriver(second),
        hold=0,
    )
    live.checkup.start()
    running(live, lambda s: s["checkup"]["status"] == "done", seconds=20)
    assert not cars
    assert live.checkup.result["ended_early"] is None
    assert len(live.checkup.result["computers"]) == 2


def test_only_one_checkup_at_a_time(watched):
    live, car = watched(obeys=False)
    car.pace = "off"
    assert live.checkup.start() is True
    assert live.checkup.start() is False


def test_the_page_can_run_a_checkup(site):
    assert get(site + "/checkup")[0] == 404
    assert post(site + "/checkup", {"do": "start", "make": "Tata"}) == 202
    assert post(site + "/checkup", {"do": "start"}) == 409
    assert post(site + "/checkup", {"do": "stop"}) == 202


@pytest.mark.parametrize(
    "body", [{}, [], {"do": "clear"}, {"do": "start", "make": "Nobody"}, {"do": "start", "year": "x"}]
)
def test_a_request_that_makes_no_sense_is_refused(site, body):
    assert post(site + "/checkup", body) == 400


def test_another_website_cannot_start_a_checkup(site):
    assert post(site + "/checkup", {"do": "start"}, Host="evil.example") == 403
    assert post(site + "/checkup", {"do": "start"}, **{"X-Dipstick": ""}) == 403
    assert post(site + "/nothing", {"do": "start"}) == 404


def test_lists_makers_and_past_checkups(site, recordings):
    assert "Corolla" in json.loads(get(site + "/makes")[2])["Toyota"]
    assert json.loads(get(site + "/checkups")[2]) == []
    (recordings / "checkup-2026-01-02T030405.json").write_text('{"schema": 2}', encoding="utf-8")
    assert json.loads(get(site + "/checkups")[2]) == ["checkup-2026-01-02T030405.json"]
    assert json.loads(get(site + "/checkups/checkup-2026-01-02T030405.json")[2]) == {"schema": 2}
    assert get(site + "/checkups/live-2026-01-02T030405.jsonl")[0] == 404


def test_a_browser_can_ask_for_every_file_at_once(tmp_path):
    server = serve(Live(simulated()), port=0, recordings=tmp_path)  # not answering yet: they have to queue
    waiting = []
    try:
        for _ in range(40):
            waiting.append(socket.create_connection(server.server_address, timeout=1))
    finally:
        for connection in waiting:
            connection.close()
        server.server_close()
    assert len(waiting) == 40
