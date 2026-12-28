"""What a person reads at the end."""

import io

from rich.console import Console

from dipstick.report import render
from dipstick.scan import run_scan
from dipstick.simulator import CLONE_REFUSES


def shown(scan):
    console = Console(file=io.StringIO(), width=100)
    console.print(render(scan.to_dict()))
    return console.file.getvalue()


def test_no_faults_is_said_plainly(connect):
    assert "No stored fault codes" in shown(run_scan(connect()))


def test_faults_are_named(connect):
    assert "P0401" in shown(run_scan(connect(stored=("P0401",))))


def test_unknown_is_never_shown_as_clean(connect):
    text = shown(run_scan(connect(garbles={"03": 99})))
    assert "No stored fault codes" not in text
    assert "could not be read" in text


def test_a_cheap_adapter_is_mentioned_calmly(connect):
    assert "low-cost copies" in shown(run_scan(connect(refuses=CLONE_REFUSES)))


def test_a_cut_off_scan_says_so(connect):
    assert "ended early" in shown(run_scan(connect(drops_after=25)))


def test_a_real_scan_is_not_labelled_simulated(connect):
    assert "Simulated" not in shown(run_scan(connect()))
    assert "Simulated" in shown(run_scan(connect(), simulated=True))


def test_one_computer_is_not_several(connect):
    scan = run_scan(connect())
    del scan.ecus["7E9"]
    assert "1 computer answering" in shown(scan)
