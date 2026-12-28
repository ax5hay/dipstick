# Architecture

Each module does one job and knows only the one below it.

| Module | Job |
|---|---|
| `cli.py` | Commands, progress, saving, messages for people |
| `report.py` | Lays out a saved scan or check-up. Works from the JSON form, so old ones can be shown again |
| `checkup.py` | The full check-up, step by step. An unfinished one can carry on |
| `options.py` | What can be done on this car with this adapter, and why |
| `computers.py` | Finds the computers in a car, who they are, and their fault codes |
| `adapter_test.py` | Finds out what the adapter can really do |
| `cars.py`, `cars_data/` | Makers' own readings, as data |
| `monitors.py` | Self-tests, their results, and what a fault was stored with |
| `scan.py` | What to ask and in what order |
| `live.py` | Reads over and over, reconnects, records, and serves the live page to this computer |
| `guided.py` | A check-up started from the page, on the connection that is already open |
| `saved.py` | Names, saves and lists scans, check-ups and recordings |
| `web/app.js` | The page: one display with four screens, where it is shown, and the clock that moves it |
| `web/data.js` | What the page knows: the car now, or a recording at one moment. Every view reads from here |
| `web/overview.js`, `readings.js`, `trends.js`, `checkup.js` | The four screens |
| `web/codriver.js`, `drive.js` | The full-screen gauges, and when they speak |
| `web/cockpit/` | The dashboard around the display, drawn from code. If it cannot be drawn, the page works without it |
| `web/engine.js` | The 3D engine, built from code and moved by the readings |
| `web/meaning.js`, `codes.js` | What each number and each common fault code means, in words |
| `web/result.js`, `session.js` | A check-up as the page shows it, and a session in memory |
| `web/vendor/` | three.js, kept here so the page needs no connection. `tools/vendor_three.sh` rebuilds it |
| `elm.py` | The ELM327 conversation: set-up, retries, matching answers to questions |
| `safety.py` | The list of commands that may be sent, and the addresses they may be sent to |
| `frames.py` | CAN frames joined into one payload per ECU (ISO 15765-2) |
| `oldframes.py` | The same for cars from before CAN (SAE J1850, ISO 9141, ISO 14230) |
| `pids.py` | Bytes to readings (SAE J1979) |
| `transports.py` | Moves bytes: serial ports (USB, classic Bluetooth) and Bluetooth LE |
| `discover.py` | Finds adapters by name |
| `simulator.py`, `garage.py` | Made-up cars and adapters, with faults that can be switched on |

## One question

1. `Adapter.send` checks the command against the read-only list. It is the only place that writes.
2. It discards anything left over, sends the command, and reads up to the `>` prompt.
3. `assemble` joins the frames. A damaged or incomplete reply is an error, never a guess.
4. The reply must repeat the question's service and PID. If it does not, it belongs to an earlier question.
5. Any of these failures means asking again, three times in all. Then the scan notes it and moves on.

If the link drops, the scan stops and returns what it has.

## The saved file

| Key | Holds |
|---|---|
| `schema` | Format version, now 1 |
| `simulated` | Whether this was the demo |
| `ended_early` | Why the scan stopped before the end, or null |
| `adapter` | Identity, voltage, protocol, refused commands, reads per second |
| `faults` | `stored`, `pending`, `permanent`: a list of codes, or null if the car did not say |
| `ecus` | By address: supported PIDs, readings with their raw bytes, and answers not decoded |
| `vin` | Null unless `--vin` was used |
| `transcript` | Every command and every line of reply. With `--vin`, this contains the VIN too |

A check-up is saved as `checkup-<time>.json` with `schema` 2. Its `standard` key holds what a scan holds, without the
transcript. The rest is `abilities` (the adapter), `readiness`, `tests`, `freeze_frame`, `computers`, `phases` (readings
at idle and at a higher speed), `options`, and `missing`: what could not be found out, and why.

## One computer at a time

`Adapter.ask` sets the adapter to one address, listens only to its reply, and sets it back before the next question to
everyone. Where a maker's reply address is not eight above the request, flow control is set by hand. "Please wait"
(`7F xx 78`) is never taken for an answer.

Only addresses set aside for diagnosis are allowed: `700` to `7FF`, and `18DAxxF1` or `18DB33F1`. Others are how a car's
computers command each other.

## The live view

An adapter answers about seven questions a second. Engine speed, manifold pressure, fuel rate and torque are
asked every round, and one slower reading takes a turn in between. The page receives changes as they happen
(server-sent events) and moves the drawing smoothly between them.

A check-up runs in the same thread, so two questions are never in the adapter at once. Between its steps it still asks for
the fast readings. While it waits for an engine speed it asks for little else, and goes on when the speed has been right
for a moment. The page starts, skips and stops it with `POST /checkup`, which needs a header that another website cannot
send. A check-up that loses its link carries on after the next connection.

Each reading is also added to `scans/live-<time>.jsonl` as `[time, name, value, unit]`. Fault codes are added
only when the car answered all three questions about them. `dipstick replay` opens the same page on these files,
without an adapter.

The engine is a drawing of a four-cylinder turbo diesel, not a model of a particular one. It turns 12 times
slower than the real thing so the eye can follow it. Colour means heat: blue is cold, orange and red are hot.

The sentences are general guidance for ordinary petrol and diesel cars, not the maker's limits. The red part of the rev
counter is a typical one for the fuel until you set your own in Co-driver.

## What is tested, and what is not

| Checked by tests | Not yet tried |
|---|---|
| Decoding, against worked examples of published formulas | A car being driven |
| A full scan over a pseudo-terminal, which the system treats as a serial port | A USB or classic Bluetooth adapter |
| A full scan of the third-party ELM327-emulator, over TCP | |
| Bluetooth LE, with a stand-in for the radio | Any car but one 1.5 turbo diesel |
| The check-up, on four simulated cars: diesel, petrol, 29-bit, and ISO 9141 | The check-up on a real car |
| Garbled, lost and late replies, dropped links, missing commands | |
| The live reader, its recordings and its server. The page's words and its handling of recordings; its looks are checked by eye | |
