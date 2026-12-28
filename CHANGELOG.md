# Changelog

Notable changes, by version. Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions: [SemVer](https://semver.org).

## [Unreleased]

First real car: a 1.5 turbo diesel, parked, engine off and idling, through a low-cost Bluetooth LE adapter.

### Added

- `dipstick checkup`: the whole car from start to finish. Every computer that answers, its part numbers and fault codes,
  self-tests and their results, readings at idle and at a higher speed, and what can be done. It keeps what it has if the
  link drops, and carries on. Tried on simulated cars only. `--demo` has four of them.
- The live page is now one display with four screens: Engine, Readings, Trends and Check-up. Cockpit view sets it in a
  dashboard with live dials, Simple view shows it alone, dark or light. Tried on simulated cars only.
- Co-driver: full-screen gauges for a device on the dash, with a shift light, a trip, warnings that take over the screen,
  and a mirrored head-up picture. Tried on simulated cars only.
- The check-up can be started, followed, skipped and stopped on the page, while the live readings go on.
- About 130 common fault codes explained in plain words, with where to look first.
- `live --demo` takes the same four cars as `checkup --demo`.
- [Features](docs/features.md): everything it does, and what each part was tried on.
- Cars from before CAN (SAE J1850, ISO 9141, ISO 14230), 29-bit addresses, and more readings for petrol engines. Tried on
  simulated cars only.
- Makers' own readings, from [OBDb](https://github.com/OBDb).
- `find` lists Bluetooth ports on Windows and Linux.
- `dipstick live`: a page with a moving 3D engine, a rev counter and shift lights, driven by the live readings.
  It says what each number means, records the session, and reconnects when the link drops. `--demo` watches a
  simulated car warming up. Choose a part to look at it closely.
- `dipstick replay`: the same page on recorded sessions, with no car or adapter. Drag through a session, or play
  it at up to 16 times the speed.

### Fixed

- The live page left out readings it had no words for, among them fuel level and air flow. All are shown now.
- A petrol engine is no longer described as a diesel.
- The page could load without some of its files on a slow computer.
- Exhaust temperatures no longer show stray decimals.
- The report no longer says "1 computers answering".
- A port already in use is explained instead of ending in a traceback.

## [0.1.0] - 2026-12-28

The first version. Tested against two simulated cars; not yet tried on a real one.

### Added

- `dipstick scan`: every standard reading the car supports, its fault codes, and raw bytes for the rest,
  saved as JSON. `--demo` scans a simulated car.
- `dipstick find`: looks for USB, Bluetooth and Bluetooth LE adapters by name.
- `dipstick show`: shows a saved scan again.
- A read-only list that every command must pass before it is sent.
