# Contributing

## Set up and check

```bash
uv sync --all-groups
uv run pytest -q
node --test tests/web/*.test.mjs   # the live page; needs Node, nothing to install
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

CI runs the same commands. No test needs a car, an adapter or a radio.

## Rules

| Rule | Why |
|---|---|
| `safety.py` allows only what reads. Say why in the pull request if you change it | Every command passes through it |
| Works on Windows, macOS and Linux | CI runs on all three |
| Test first, and see it fail | A test that never failed proves nothing |
| A formula needs a published source and a worked example in `tests/test_pids.py` | A wrong reading is worse than none |
| If the car did not answer, say so | "Unknown" must never look like "no faults" |
| No scans, VINs or number plates in the repository | They identify a car and its owner |
| Mark anything not tried on a real car as not tried | Simulators are kinder than cars |

Commits: `type(scope): what`, then why.

After changing the report, run `uv run python tools/make_images.py` to redraw the picture in the README.
