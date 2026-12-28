"""Fetch car readings from OBDb into the package, with the commit each file came from.

    uv run python tools/fetch_obdb.py Tata Hyundai Toyota-Corolla

Files already fetched stay, so one repository can be added or brought up to date on its own. A repository
with no readings is not saved. The data is CC BY-SA 4.0: it keeps its own licence and notice.
"""

import argparse
import json
import re
import urllib.request
from pathlib import Path

FOLDER = Path(__file__).parents[1] / "src" / "dipstick" / "cars_data" / "obdb"
API = "https://api.github.com/repos/OBDb"
RAW = "https://raw.githubusercontent.com/OBDb"
TIMEOUT = 60

NOTICE = """# Car readings from OBDb

The `.json` files here, except `sources.json`, are copies of `signalsets/v3/default.json` from
[OBDb](https://github.com/OBDb), by the OBDb contributors, unchanged. They are licensed under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); the licence is in `LICENSE`. dipstick's own
licence does not apply to them.

## If you build on this data

OBDb asks anyone shipping a product with its data to get in touch before launching: obdb@clutch.engineering,
or the Pelican Discord (https://discord.gg/AdJNJqF5vC). Each file carries that notice.

## Where each file came from

| Repository | Commit |
|---|---|
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("repositories", nargs="+", help="names under github.com/OBDb, such as Tata")
    names = parser.parse_args().repositories
    FOLDER.mkdir(parents=True, exist_ok=True)
    record = FOLDER / "sources.json"
    sources = json.loads(record.read_text(encoding="utf-8")) if record.exists() else {}
    for name in names:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", name):
            parser.error(f"{name!r} is not a repository name")
        commit = json.loads(_get(f"{API}/{name}/commits/HEAD"))["sha"]
        content = _get(f"{RAW}/{name}/{commit}/signalsets/v3/default.json")
        count = len(json.loads(content)["commands"])
        if not count:
            print(f"{name}: holds no readings, so it was not saved")
            continue
        (FOLDER / f"{name}.json").write_bytes(content)
        (FOLDER / "LICENSE").write_bytes(_get(f"{RAW}/{name}/{commit}/LICENSE"))
        sources[name] = commit
        print(f"{name}: {count} commands at {commit[:8]}")
    record.write_text(json.dumps(sources, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rows = "".join(f"| {name} | `{commit}` |\n" for name, commit in sorted(sources.items()))
    (FOLDER / "NOTICE.md").write_text(NOTICE + rows, encoding="utf-8")


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "obdb-fetch"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        content: bytes = response.read()
    return content


if __name__ == "__main__":
    main()
