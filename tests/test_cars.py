"""Car profiles, on invented files, and a check that everything shipped can be asked safely."""

import json

import pytest

from dipstick import cars
from dipstick.elm import Address
from dipstick.safety import check


def command(hdr="710", did="2A07", signals=None, **more):
    return {"hdr": hdr, "cmd": {"22": did}, "signals": signals or [signal()]} | more


def signal(name="Volts", path="Battery", **fmt):
    return {"id": name, "name": name, "path": path, "fmt": fmt or {"len": 8, "max": 255, "unit": "volts"}}


@pytest.fixture
def shelf(tmp_path, monkeypatch):
    """Put invented files where the shipped ones live."""
    (tmp_path / "obdb").mkdir()
    monkeypatch.setattr(cars, "DATA", tmp_path)

    def put(name, *commands, **more):
        (tmp_path / "obdb" / f"{name}.json").write_text(
            json.dumps({"commands": list(commands)} | more), encoding="utf-8"
        )

    return put


def one(shelf, fmt, data):
    shelf("Acme", command(signals=[signal(**fmt)]))
    [question] = cars.load("Acme", None, None).questions
    [decoded] = question.signals
    return decoded.decode(bytes.fromhex(data))


@pytest.mark.parametrize(
    ("fmt", "data", "value"),
    [
        ({"len": 8, "max": 255, "unit": "volts"}, "7B", 123),
        ({"bix": 8, "len": 8, "max": 255, "unit": "volts"}, "007B", 123),
        ({"bix": 4, "len": 8, "max": 255, "unit": "volts"}, "0AB0", 0xAB),
        ({"len": 16, "max": 9999, "mul": 3, "div": 10, "add": -40, "unit": "scalar"}, "03E8", 260),
        ({"len": 8, "max": 127, "min": -128, "sign": True, "unit": "celsius"}, "FF", -1),
        ({"len": 16, "max": 65535, "blsb": True, "unit": "scalar"}, "E803", 1000),
        ({"len": 8, "max": 100, "unit": "percent"}, "65", None),  # above max
        ({"len": 8, "max": 100, "min": 10, "unit": "percent"}, "09", None),  # below min
        ({"len": 8, "max": 127, "sign": True, "unit": "celsius"}, "FF", None),  # OBDb: min is 0 if not said
        ({"len": 8, "max": 0, "unit": "scalar"}, "07", 7),  # limits that make no range do not count
        ({"len": 8, "max": 99.2, "min": -100, "mul": 100, "div": 128, "add": -100, "unit": "percent"},
         "FF", 99.219),  # the file's limits are rounded: within half a step is within them
        ({"len": 8, "max": 250, "nullmax": 200, "unit": "scalar"}, "C8", None),
        ({"len": 8, "max": 250, "nullmin": 0, "unit": "scalar"}, "00", None),
        ({"len": 16, "max": 65535, "unit": "scalar"}, "01", None),  # reply too short
        ({"len": 2, "map": {"1": "PARK", "2": {"value": "FL", "description": "Front left"}}}, "40", "PARK"),
        ({"len": 2, "map": {"2": {"value": "FL", "description": "Front left"}}}, "80", "Front left"),
        ({"len": 2, "map": {"1": "PARK"}}, "C0", None),  # not in the map
        ({"len": 1, "max": 1, "unit": "offon"}, "80", "on"),
        ({"len": 1, "max": 1, "unit": "noyes"}, "00", "no"),
        ({"len": 24, "unit": "ascii"}, "414243", "ABC"),
        ({"len": 16, "unit": "hex"}, "0A1B", "0A1B"),
    ],
)  # fmt: skip
def test_decoding(shelf, fmt, data, value):
    assert one(shelf, fmt, data) == (pytest.approx(value, abs=0.001) if isinstance(value, float) else value)


@pytest.mark.parametrize(
    ("theirs", "ours"),
    [("celsius", "°C"), ("bars", "bar"), ("kilometersPerHour", "km/h"), ("volts", "V"),
     ("percent", "%"), ("kilopascal", "kPa"), ("newtonMeters", "Nm"), ("scalar", ""), ("unknown", "")],
)  # fmt: skip
def test_units_are_the_short_ones(shelf, theirs, ours):
    shelf("Acme", command(signals=[signal(len=8, max=255, unit=theirs)]))
    [question] = cars.load("Acme", None, None).questions
    assert question.signals[0].unit == ours


def test_names_and_groups(shelf):
    shelf(
        "Acme", command(signals=[signal("Pack volts", "Battery.Cells"), signal("Secret") | {"hidden": True}])
    )
    [question] = cars.load("acme", None, None).questions
    assert [(s.name, s.group) for s in question.signals] == [("Pack volts", "Battery.Cells")]
    assert question.command == "222A07"


@pytest.mark.parametrize(
    ("entry", "address"),
    [
        (command("710"), Address("710", "718")),
        (command("710", rax="77A"), Address("710", "77A")),
        (command("DA10"), Address("18DA10F1", "18DAF110")),
        (command("DA10", rax="28"), Address("18DA10F1", "18DAF128")),
        (command("DA10", rax="DAF111"), Address("18DA10F1", "18DAF111")),
    ],
)
def test_addresses(shelf, entry, address):
    shelf("Acme", entry)
    [question] = cars.load("Acme", None, None).questions
    assert question.address == address


@pytest.mark.parametrize(
    "entry",
    [
        {"hdr": "7E4", "cmd": {"21": "01"}, "signals": [signal()]},
        command("6F5"),  # not an address set aside for diagnosis
        command("7DF"),  # asks everyone at once, so no one computer answers
        command("DB33"),
        command("DA10", pri="14"),  # the adapter only asks at priority 18
        command("DA10", tst="7B"),
        command("710", eax="2A"),
        command("710", din="03"),
        command("710", proto="14230"),
        command("710", did="F190"),  # the VIN
        command("710", did="F18C"),  # the serial number
        command("710", did="10"),
        command("710", rax="608"),
    ],
)
def test_what_cannot_be_asked_safely_is_left_out(shelf, entry):
    shelf("Acme", entry)
    assert cars.load("Acme", None, None).questions == ()


@pytest.mark.parametrize(
    ("limits", "asked", "not_asked"),
    [
        ({"from": 2015, "to": 2018}, [2015, 2018], [2014, 2019]),
        ({"to": 2018}, [2010, 2018], [2019]),
        ({"from": 2019}, [2019, 2030], [2018]),
        ({"from": 2027, "to": 2020}, [2020, 2027], [2021, 2026]),  # OBDb: up to `to`, or from `from` on
        ({"years": [2012, 2030]}, [2012, 2030], [2013]),
        ({"to": 2014, "years": [2030]}, [2014, 2030], [2015]),
    ],
)
def test_year_filter(shelf, limits, asked, not_asked):
    shelf("Acme", command(filter=limits))
    for year in asked:
        assert cars.load("Acme", None, year).questions
    for year in not_asked:
        assert not cars.load("Acme", None, year).questions


def test_with_no_year_a_question_read_two_ways_is_left_out(shelf):
    old = command(filter={"to": 2020}, signals=[signal(len=8, max=255, unit="volts")])
    new = command(filter={"from": 2021}, signals=[signal(len=8, max=255, div=10, unit="volts")])
    agreed = command(did="2A08", filter={"to": 2020})
    shelf("Acme", old, new, agreed)
    assert [q.command for q in cars.load("Acme", None, None).questions] == ["222A08"]
    assert [q.command for q in cars.load("Acme", None, 2022).questions] == ["222A07"]


def test_the_model_is_added_to_the_make_and_wins_over_it(shelf):
    shelf("Acme", command(signals=[signal("From the make")]), command(did="0001"))
    shelf("Acme-Rocket", command(signals=[signal("From the model")]), command(did="0002"))
    profile = cars.load("ACME", "rocket", None)
    assert (profile.make, profile.model) == ("Acme", "Rocket")
    names = {q.command: q.signals[0].name for q in profile.questions}
    assert names == {"222A07": "From the model", "220001": "Volts", "220002": "Volts"}
    assert cars.makes() == ["Acme"]
    assert cars.models("acme") == ["Rocket"]


def test_an_unknown_model_gets_the_makes_own_and_is_not_named(shelf):
    shelf("Acme", command())
    profile = cars.load("Acme", "Anvil", None)
    assert profile.model == ""
    assert profile.questions


def test_computers_are_named_in_the_words_the_options_use(shelf):
    ecu = [
        {"hdr": "710", "type": "gateway"},
        {"hdr": "7E1", "type": "transmission"},
        {"hdr": "DA28", "type": "abs"},
        {"hdr": "751", "type": "tpms", "filter": {"from": 2020}},
    ]
    shelf("Acme", command(), ecu=ecu)
    assert cars.load("Acme", None, 2019).computers == {
        "710": "Gateway",
        "7E1": "Gearbox",
        "18DA28F1": "Brakes",
    }


@pytest.mark.parametrize("make, model", [("Nobody", None), ("Acme", None), ("Acme", "Anvil")])
def test_a_car_with_nothing_is_an_error(shelf, make, model):
    shelf("Acme-Rocket", command())
    with pytest.raises(cars.ProfileError, match="no profile"):
        cars.load(make, model, None)


@pytest.mark.parametrize(
    "text",
    [
        "{",
        "[]",
        '{"commands": [{"hdr": "710"}]}',
        '{"commands": [{"hdr": "710", "cmd": {"22": "0001"}, "signals": [{}]}]}',
    ],
)
def test_a_damaged_file_says_which(shelf, tmp_path, text):
    (tmp_path / "obdb" / "Acme.json").write_text(text, encoding="utf-8")
    with pytest.raises(cars.ProfileError, match=r"Acme\.json is damaged"):
        cars.load("Acme", None, None)


def test_everything_shipped_can_be_asked_safely():
    assert cars.makes()
    for make in cars.makes():
        for model in [None, *cars.models(make)]:
            for year in (None, 2015, 2024):
                try:
                    profile = cars.load(make, model, year)
                except cars.ProfileError:
                    assert model is None  # a make with no set of its own
                    continue
                for question in profile.questions:
                    check(question.command)
                    check("ATSH" + question.address.request[-6:])
                    check("ATCRA" + question.address.reply)
                    assert question.command not in ("22F190", "22F18C")
                    for decoded in question.signals:
                        decoded.decode(bytes(64))
                        decoded.decode(b"\xff" * 64)


def test_shipped_data_keeps_its_licence_and_notice():
    folder = cars.DATA / "obdb"
    notice = (folder / "NOTICE.md").read_text(encoding="utf-8")
    assert "Attribution-ShareAlike 4.0" in (folder / "LICENSE").read_text(encoding="utf-8")
    assert "before" in notice and "obdb@clutch.engineering" in notice
    sources = json.loads((folder / "sources.json").read_text(encoding="utf-8"))
    for name, commit in sources.items():
        assert commit in notice
        assert "notice" in json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
