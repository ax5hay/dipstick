<p align="center">
  <img src="docs/images/banner.svg" alt="dipstick: reads a car over OBD-II" width="880">
</p>

<p align="center">
  <b>Plug a cheap ELM327 adapter into your car, and see everything it is willing to say.</b><br>
  Every fault in every computer it can reach, every reading in plain words, live or recorded.
</p>

<p align="center">
  <img alt="Python 3.12+" src="https://img.shields.io/badge/Python-3.12%2B-d9962e?style=for-the-badge&labelColor=1b1916">
  <img alt="The car: read-only" src="https://img.shields.io/badge/The_car-read--only-7fa86b?style=for-the-badge&labelColor=1b1916">
  <img alt="Links: Bluetooth, Bluetooth LE, USB" src="https://img.shields.io/badge/Links-Bluetooth_·_LE_·_USB-a39c8d?style=for-the-badge&labelColor=1b1916">
  <img alt="Data: stays on this computer" src="https://img.shields.io/badge/Data-stays_here-a39c8d?style=for-the-badge&labelColor=1b1916">
</p>

---

<p align="center">
  <img src="docs/images/cockpit.jpg" alt="The cockpit: five live dials in a carbon dashboard, around a display with a moving 3D engine and its readings" width="920"><br>
  <sub><i>The cockpit, watching a simulated car warm up. The engine moves with the readings, and the rev needle changes colour on its way to the limit.</i></sub>
</p>

> **Status: early, and a hobby.** Reading and watching have been tried on one real car, a 1.5 turbo diesel, parked,
> through a low-cost Bluetooth LE adapter. The check-up, the new views, petrol cars and older cars have only been tried on
> simulated ones. [Features](docs/features.md) says which is which.

## What it does

### Checks the whole car

It finds every computer that answers, reads the faults each one holds, and says what common codes mean and where to look
first. It asks you to hold 2,500 rpm, shows how close you are, and goes on by itself. If a computer does not answer, it
says so instead of saying "no faults".

<p align="center">
  <img src="docs/images/checkup.jpg" alt="A finished check-up: two fault codes, what they mean, where to look first, and which computer holds them" width="880">
</p>

### Says what the numbers mean

Every reading the car gives, in plain words, with its usual range. **Simple** view shows the same data without the
dashboard, dark or light.

<p align="center">
  <img src="docs/images/readings.jpg" alt="Simple view in light colours: readings in groups, each with a sentence and a range" width="880">
</p>

### Looks inside

Choose a part to see it closely. Blue is cold, orange is hot.

<p align="center">
  <img src="docs/images/cylinders.jpg" alt="A close-up of four cylinders, one of them firing, beside engine speed, load and torque" width="880">
</p>

### Remembers

Each session is recorded. Play it again, faster if you like, and compare up to four readings at the same moment.

<p align="center">
  <img src="docs/images/trends.jpg" alt="Coolant, oil, engine speed and air pressure over a recorded drive, one above the other" width="880">
</p>

### Rides along

**Co-driver** fills the screen of a device on the dash with large gauges. It speaks up only when something matters, has a
shift light and a mirrored head-up picture for the windscreen, and locks its buttons while the car moves. It runs on the
computer the adapter is connected to; a phone app is planned.

<p align="center">
  <img src="docs/images/co-driver.jpg" alt="Co-driver: road speed inside a large rev counter, with coolant, oil, boost and fuel beside it" width="760">
</p>

The full list, and what is planned: **[Features](docs/features.md)**.

## Try it without a car

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run dipstick live --demo      # watch it, and check it, on a page in your browser
uv run dipstick checkup --demo   # the same check-up in the terminal
uv run dipstick scan --demo      # read the engine once
```

## With a car

```bash
uv run dipstick find        # is the adapter there?
uv run dipstick checkup     # check the whole car, and save it in scans/
uv run dipstick live        # watch it live, and record it in scans/
uv run dipstick replay      # play a recorded session again, without the car
uv run dipstick scan        # read the engine once, and save it in scans/
uv run dipstick show scans/2026-01-02T030405.json
```

`--demo` also takes `petrol`, `modern` or `old`. It runs on Windows, macOS and Linux. `--make` adds a maker's own readings, where they are known;
`dipstick checkup --make list` shows which. `--deep` looks for computers at every address.

Park first, then turn the ignition on. Pairing, what to expect, and what to do when it will not connect:
[In the car](docs/in-the-car.md).

## What it reads

| Area | What you get, if the car offers it |
|------|------------------------------------|
| **Engine** | Speed, load, coolant and oil temperature, torque, voltage |
| **Air** | Manifold (boost) pressure, air flow, EGR, intake and outside temperature |
| **Fuel** | Level, rate, rail pressure, injection or spark timing, fuel corrections |
| **Exhaust** | Exhaust, catalyst and particulate filter temperatures |
| **Faults** | Codes from the engine and the other computers, and what the engine was doing when one was stored |
| **Other computers** | Which ones answer, their part and software numbers, and the maker's own readings where they are known |
| **Self-tests** | Which have finished since the codes were cleared, and their results |
| **Everything else** | The raw bytes, so a formula added later works on old scans |

The car is asked what it supports first, so nothing is assumed about the model.

## What it never does

| Promise | Where it is kept |
|---------|------------------|
| Never clears a fault code, changes a setting or operates a part | [`safety.py`](src/dipstick/safety.py): a list of what is allowed, checked before every send |
| Never opens a device you did not choose, unless its name says it is an adapter | [`discover.py`](src/dipstick/discover.py), [`cli.py`](src/dipstick/cli.py) |
| Never asks for your VIN or serial numbers unless you add `--vin` | [`scan.py`](src/dipstick/scan.py), [`computers.py`](src/dipstick/computers.py) |
| Never sends anything off this computer | The live page answers this computer only: [`live.py`](src/dipstick/live.py) |

## How it works

```mermaid
%%{init: {'theme':'base','themeVariables':{'fontFamily':'Inter, Helvetica, Arial, sans-serif','primaryColor':'#2a2620','primaryTextColor':'#f1ece0','primaryBorderColor':'#d9962e','lineColor':'#d9962e','tertiaryColor':'#1b1916'}}}%%
flowchart LR
    CLI["dipstick checkup"] --> SCAN["Check-up<br/>every computer, fault and reading"]
    SCAN --> ELM["Adapter<br/>ask, check, ask again"]
    ELM --> SAFE{{"Read-only list"}}
    SAFE --> LINK["Serial · Bluetooth LE"]
    LINK --> CAR(["ELM327 and car"])
    CAR -.->|frames| ELM
    SCAN --> FILE[("scans/*.json")]
    FILE --> REP["Report"]
    LIVE["dipstick live"] --> ELM
    LIVE --> PAGE["Page in your browser"]
```

## Documentation

| Doc | Read it for |
|-----|-------------|
| [Features](docs/features.md) | Everything it does, what it was tried on, and what is planned |
| [In the car](docs/in-the-car.md) | Pairing, the first scan, and what to do when it fails |
| [Architecture](docs/architecture.md) | How a question becomes a reading, and the saved format |
| [Contributing](CONTRIBUTING.md) | Set up, check and change it |
| [Changelog](CHANGELOG.md) | What changed |

## Licence

Readable, not open source: see [LICENSE](LICENSE). These parts belong to others and keep their own licences:

| Part | From | Licence |
|---|---|---|
| [`cars_data/obdb`](src/dipstick/cars_data/obdb) | [OBDb](https://github.com/OBDb) and its contributors | CC BY-SA 4.0 |
| [`web/vendor/three.js`](src/dipstick/web/vendor) | [three.js](https://threejs.org) | MIT |
| [`web/vendor/mona-sans*`](src/dipstick/web/vendor) | [Mona Sans](https://github.com/github/mona-sans) | SIL Open Font License 1.1 |
