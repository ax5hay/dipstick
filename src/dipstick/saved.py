"""Scans, check-ups and recordings kept on this computer."""

import json
from pathlib import Path

from dipstick.checkup import Checkup
from dipstick.scan import Scan


def save(scan: Scan | Checkup, folder: Path, prefix: str = "") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    stamp = prefix + scan.taken_at[:19].replace(":", "")
    text = json.dumps(scan.to_dict(), indent=2, ensure_ascii=False) + "\n"
    number = 1
    while True:
        path = folder / (f"{stamp}.json" if number == 1 else f"{stamp}-{number}.json")
        try:
            with path.open("x", encoding="utf-8") as file:
                file.write(text)
            return path
        except FileExistsError:
            number += 1


def find_recordings(folder: Path) -> list[str]:
    """Names of recorded sessions, newest first."""
    return _names(folder, "live-*.jsonl")


def find_checkups(folder: Path) -> list[str]:
    """Names of saved check-ups, newest first."""
    return _names(folder, "checkup-*.json")


def _names(folder: Path, pattern: str) -> list[str]:
    return sorted((path.name for path in folder.glob(pattern) if path.stat().st_size), reverse=True)
