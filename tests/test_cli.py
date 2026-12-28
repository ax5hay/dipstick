"""The commands, as a person would run them."""

import json
import os
import socket
import subprocess
import sys

import pytest

from dipstick import cli
from dipstick.discover import Candidate


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(cli, "DEMO_LATENCY", 0)


@pytest.fixture
def nearby(monkeypatch):
    """Decide what the search finds, so tests never use the real radio."""

    def _nearby(*candidates):
        monkeypatch.setattr(cli, "search", lambda seconds: list(candidates))

    return _nearby


def test_demo_shows_a_scan_and_says_it_is_simulated(capsys):
    assert cli.main(["scan", "--demo"]) == 0
    out = capsys.readouterr().out
    assert "Engine speed" in out
    assert "Simulated" in out


def test_demo_saves_only_where_told(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cli.main(["scan", "--demo"])
    assert list(tmp_path.iterdir()) == []
    cli.main(["scan", "--demo", "--out", "kept"])
    [saved] = (tmp_path / "kept").glob("*.json")
    assert json.loads(saved.read_text(encoding="utf-8"))["simulated"] is True


def test_two_scans_in_the_same_second_both_survive(tmp_path):
    for _ in range(2):
        cli.main(["scan", "--demo", "--out", str(tmp_path)])
    assert len(list(tmp_path.glob("*.json"))) == 2


def test_a_saved_scan_can_be_shown_again(tmp_path, capsys):
    cli.main(["scan", "--demo", "--out", str(tmp_path)])
    capsys.readouterr()
    [saved] = tmp_path.glob("*.json")
    assert cli.main(["show", str(saved)]) == 0
    assert "Engine speed" in capsys.readouterr().out


def test_showing_something_else_explains_itself(tmp_path, capsys):
    other = tmp_path / "other.json"
    other.write_text("[]", encoding="utf-8")
    assert cli.main(["show", str(other)]) == 1
    assert "not a dipstick scan" in capsys.readouterr().err


def test_no_adapter_gives_directions(nearby, capsys):
    nearby()
    assert cli.main(["scan"]) == 1
    assert "Bluetooth settings" in capsys.readouterr().err


def test_several_adapters_asks_which(nearby, capsys):
    nearby(Candidate("/dev/cu.OBDII", "OBDII", "Bluetooth"), Candidate("AA-BB", "V-LINK", "Bluetooth LE"))
    assert cli.main(["scan"]) == 1
    err = capsys.readouterr().err
    assert "--port /dev/cu.OBDII" in err
    assert "--port AA-BB" in err


def test_an_adapter_that_is_gone_is_explained(capsys):
    assert cli.main(["scan", "--port", "/dev/cu.not-a-real-adapter"]) == 1
    assert "/dev/cu.not-a-real-adapter" in capsys.readouterr().err


def test_find_lists_what_is_nearby(nearby, capsys):
    nearby(Candidate("/dev/cu.OBDII", "OBDII", "Bluetooth"))
    assert cli.main(["find"]) == 0
    assert "OBDII" in capsys.readouterr().out


def test_an_unfamiliar_usb_device_is_never_used_without_asking(nearby, capsys, monkeypatch):
    monkeypatch.setattr(cli, "open_transport", lambda *a: pytest.fail("opened a device nobody chose"))
    nearby(Candidate("/dev/cu.usbserial-1410", "usbserial-1410", "USB"))
    assert cli.main(["scan"]) == 1
    assert "--port /dev/cu.usbserial-1410" in capsys.readouterr().err


def test_replay_without_recordings_explains_itself(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["replay", "--no-open"]) == 1
    assert "dipstick live" in capsys.readouterr().err


def test_a_page_already_open_is_explained(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "scans").mkdir()
    (tmp_path / "scans" / "live-2026-01-02T030405.jsonl").write_text(
        '[1.0, "Engine speed", 800, "rpm"]\n', encoding="utf-8"
    )
    with socket.create_server(("127.0.0.1", 0)) as taken:
        port = str(taken.getsockname()[1])
        assert cli.main(["replay", "--no-open", "--web-port", port]) == 1
    assert "--web-port" in capsys.readouterr().err


@pytest.mark.parametrize("car", ["diesel", "petrol", "modern", "old"])
def test_a_checkup_of_every_simulated_car_is_shown_and_can_be_shown_again(car, tmp_path, capsys):
    assert cli.main(["checkup", "--demo", car, "--out", str(tmp_path)]) == 0
    first = capsys.readouterr().out
    assert "Simulated" in first
    assert "Ready" in first
    [saved] = tmp_path.glob("checkup-*.json")
    assert cli.main(["show", str(saved)]) == 0
    assert "Not on this car, or not yet" in capsys.readouterr().out


def test_a_checkup_says_what_is_wrong_first(capsys):
    cli.main(["checkup", "--demo", "petrol", "--deep"])
    out = capsys.readouterr().out
    assert "2 fault codes to look at: C1162, P0171. 1 computer did not say." in out


def test_what_is_not_built_yet_is_said_once(capsys):
    cli.main(["checkup", "--demo", "petrol"])
    out = capsys.readouterr().out
    assert out.count("later version") == 1
    assert "cylinder balance" in " ".join(out.split())


def test_makers_with_their_own_readings_are_listed(capsys):
    assert cli.main(["checkup", "--make", "list"]) == 0
    assert "Toyota" in capsys.readouterr().out


def test_a_maker_nobody_has_mapped_is_explained(capsys):
    assert cli.main(["checkup", "--demo", "--make", "Nobody"]) == 1
    assert "--make list" in capsys.readouterr().err


def test_nobody_at_the_keyboard_skips_what_needs_a_person(monkeypatch):
    def gone(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", gone)
    assert cli._AtTheKeyboard().ready("Start the engine.") is False


def test_a_report_can_be_sent_to_a_file_on_windows():
    """Python writes files there in an old character set that has no tick in it."""
    old = os.environ | {"PYTHONIOENCODING": "cp1252"}
    command = [sys.executable, "-m", "dipstick.cli", "checkup", "--demo", "petrol"]
    done = subprocess.run(command, capture_output=True, env=old, check=False)
    assert done.returncode == 0, done.stderr.decode(errors="replace")
    assert "✓  No pending fault codes" in done.stdout.decode("utf-8")
