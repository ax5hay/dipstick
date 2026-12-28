"""A scan, laid out for a person. Works from the saved form, so old scans can be shown again."""

from typing import Any

from rich import box
from rich.console import Group, RenderableType
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from dipstick.checkup import summary
from dipstick.options import LATER

OIL = "#d9962e"
QUIET = "#8a8478"
GOOD = "#7fa86b"
BAD = "#d0573f"

_GROUPS = {
    "Engine": {0x01, 0x04, 0x05, 0x0C, 0x0D, 0x1C, 0x1F, 0x42, 0x43, 0x5C, 0x61, 0x62, 0x63},
    "Air": {0x0B, 0x0F, 0x10, 0x11, 0x2C, 0x2D, 0x33, 0x45, 0x46, 0x4C},
    "Fuel": {0x22, 0x23, 0x2F, 0x51, 0x59, 0x5D, 0x5E},
    "Exhaust": {0x78, 0x7C},
}
_OTHER = "Everything else"


def render(scan: dict[str, Any]) -> RenderableType:
    parts: list[RenderableType] = [_header(scan)]
    if scan["ended_early"]:
        parts.append(Text(f"This scan ended early: {scan['ended_early']}", style=BAD))
    parts += [_faults(scan["faults"]), _readings(scan["ecus"])]
    undecoded = sum(len(ecu["undecoded"]) for ecu in scan["ecus"].values())
    if undecoded:
        parts.append(Text(f"{undecoded} more answered, but not decoded yet. Kept as raw bytes.", style=QUIET))
    parts += [Text(note, style=QUIET) for note in scan["notes"]]
    return Group(*parts)


def render_checkup(checkup: dict[str, Any]) -> RenderableType:
    standard = checkup["standard"]
    parts: list[RenderableType] = [_header(standard)] if standard else []
    parts.append(Text(summary(checkup) + "\n", style="bold"))
    if checkup["ended_early"]:
        parts.append(Text(f"This check-up is not finished: {checkup['ended_early']}\n", style=BAD))
    if standard:
        parts.append(_faults(standard["faults"]))
    if checkup["computers"]:
        parts.append(_computers(checkup["computers"]))
    waiting = [monitor["name"] for monitor in checkup["readiness"] if not monitor["ready"]]
    if waiting:
        parts.append(Text(f"Self-tests not finished yet: {', '.join(waiting)}\n", style=QUIET))
    failed = [result for result in checkup["tests"] if not result["passed"]]
    if failed:
        parts.append(Text(f"{len(failed)} of the car's own tests were outside their limits.\n", style=BAD))
    if standard:
        parts.append(_readings(standard["ecus"]))
    parts.append(_options(checkup["options"]))
    parts += [Text(note, style=QUIET) for note in checkup["missing"]]
    return Group(*parts)


def _computers(computers: list[dict[str, Any]]) -> Table:
    table = Table(box=None, padding=(0, 2), show_header=False)
    table.add_row(Text("Computers", style=f"bold {OIL}"))
    for computer in computers:
        identity = computer["identity"]
        name = computer["role"] or identity.get("Name") or "Unknown"
        faults = computer["faults"]
        if faults is None:
            said = Text("did not say", style=QUIET)
        elif faults:
            said = Text(", ".join(f"{fault['code']} ({fault['state']})" for fault in faults), style=BAD)
        else:
            said = Text("no fault codes", style=GOOD)
        part = Text(identity.get("Part number", ""), style=QUIET)
        table.add_row("  " + name, Text(computer["address"]["request"], style=QUIET), part, said)
    return table


def _options(options: list[dict[str, Any]]) -> Table:
    table = Table(box=None, padding=(0, 2), show_header=False)
    table.add_column()
    table.add_column(style=QUIET)
    groups = {"ready": "Ready", "untested": "Possible, untested", "not here": "Not on this car, or not yet"}
    for group, title in groups.items():
        found = [option for option in options if option["group"] == group]
        if found:
            table.add_row(Text(title, style=f"bold {OIL}"))
        for option in found:
            if not option["why"].startswith(LATER):
                table.add_row("  " + option["title"], option["why"])
    later = [
        option["title"][0].lower() + option["title"][1:]
        for option in options
        if option["why"].startswith(LATER)
    ]
    if later:
        table.add_row("  Repairs and resets", f"{LATER} Planned: {'; '.join(later)}.")
    return table


def _header(scan: dict[str, Any]) -> Panel:
    adapter = scan["adapter"]
    facts = Table.grid(padding=(0, 2))
    facts.add_column(style=QUIET)
    facts.add_column()
    facts.add_row("Taken", scan["taken_at"].replace("T", " ")[:16])
    count = len(scan["ecus"])
    facts.add_row("Car", f"{adapter['protocol']}, {count} computer{'' if count == 1 else 's'} answering")
    if scan["vin"]:
        facts.add_row("VIN", scan["vin"])
    chip = adapter["identity"] or "unknown"
    if adapter["voltage"] is not None:
        chip += f", {adapter['voltage']} V at the port"
    if adapter["reads_per_second"]:
        chip += f", {adapter['reads_per_second']} reads a second"
    facts.add_row("Adapter", chip)
    if adapter["refused"]:
        facts.add_row(
            "",
            f"Does not know {', '.join(adapter['refused'])}. Usual for low-cost copies; it can still read.",
        )
    title = "Simulated car, not a real one" if scan["simulated"] else "Your car"
    return Panel(facts, title=title, title_align="left", border_style=OIL, box=box.ROUNDED, padding=(1, 2))


def _faults(faults: dict[str, list[str] | None]) -> Text:
    text = Text()
    for kind, codes in faults.items():
        if codes is None:
            text.append(f"  ?  {kind.capitalize()} fault codes could not be read\n", style=QUIET)
        elif codes:
            text.append(f"  !  {kind.capitalize()} fault codes: {', '.join(codes)}\n", style=BAD)
        else:
            text.append(f"  ✓  No {kind} fault codes\n", style=GOOD)
    return text


def _readings(ecus: dict[str, Any]) -> Table:
    table = Table(box=None, padding=(0, 2), show_header=False)
    table.add_column(min_width=40)
    table.add_column(justify="right", style="bold")
    table.add_column(style=QUIET)
    table.add_column(style=QUIET)
    rows = [(address, reading) for address, ecu in ecus.items() for reading in ecu["readings"]]
    for title in [*_GROUPS, _OTHER]:
        group = [row for row in rows if _group(row[1]) == title]
        if group:
            table.add_row(Text(title, style=f"bold {OIL}"))
        for address, reading in group:
            where = address if len(ecus) > 1 else ""
            table.add_row("  " + reading["name"], _number(reading["value"]), reading["unit"], where)
    return table


def _group(reading: dict[str, Any]) -> str:
    pid = int(reading["pid"], 16)
    return next((title for title, pids in _GROUPS.items() if pid in pids), _OTHER)


def _number(value: float | int | str) -> str:
    return f"{value:,.1f}" if isinstance(value, float) else f"{value:,}" if isinstance(value, int) else value
