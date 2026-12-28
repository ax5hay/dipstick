"""Draw docs/images/scan.svg from a real run of the demo, so the picture never drifts from the program."""

import io
from pathlib import Path

from rich.console import Console
from rich.terminal_theme import TerminalTheme

from dipstick.elm import Adapter
from dipstick.report import render
from dipstick.scan import run_scan
from dipstick.simulator import CLONE_REFUSES, Loopback, Quirks, SimulatedElm

WARM = TerminalTheme(
    (27, 25, 22),
    (241, 236, 224),
    [
        (27, 25, 22),
        (208, 87, 63),
        (127, 168, 107),
        (217, 150, 46),
        (122, 146, 168),
        (168, 130, 150),
        (120, 160, 155),
        (241, 236, 224),
    ],
)


def main() -> None:
    car = SimulatedElm(Quirks(refuses=CLONE_REFUSES, stored=("P0401",)))
    scan = run_scan(Adapter(Loopback(car)), simulated=True).to_dict()
    scan["taken_at"] = "2026-12-28T09:00:00+05:30"
    console = Console(
        record=True, width=92, file=io.StringIO(), force_terminal=True, color_system="truecolor"
    )
    console.print(render(scan))
    path = Path(__file__).parent.parent / "docs/images/scan.svg"
    path.write_text(console.export_svg(title="dipstick scan --demo", theme=WARM), encoding="utf-8")


if __name__ == "__main__":
    main()
