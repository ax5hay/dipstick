# In the car

## Before you start

- Park in the open air. A running diesel in a closed space is dangerous.
- Neutral (or park), handbrake on.
- Run scans and check-ups while parked. Never use the laptop while driving.

## Connect

1. Plug the adapter into the OBD port. It is a 16-pin socket, usually under the dashboard on the driver's side.
2. Turn the ignition on. The engine can stay off for the first scan; start it for live values that mean something.
3. Pair the adapter in the laptop's Bluetooth settings. It is usually called `OBDII`, with PIN `1234` or `0000`.
   macOS may show it as "Not Connected" after pairing. That is normal: it connects when a program opens it.
   Some low-cost adapters are Bluetooth LE and need no pairing, so try step 4 first.
4. Run `uv run dipstick find`. The adapter should be listed.
5. Run `uv run dipstick live` and open **Check-up**, or run `uv run dipstick checkup` in the terminal. It says when to
   start the engine, and any step can be skipped.

On Windows a paired adapter appears as a port such as `COM5`, often two of them. Use the one marked *outgoing* in the
Bluetooth settings: `--port COM5`. On Linux, bind it first with `rfcomm`, then use `--port /dev/rfcomm0`. A Wi-Fi adapter
needs no pairing: join its network, then use `--port socket://192.168.0.10:35000`, with the address from its manual.

A Bluetooth LE adapter does not need pairing. The terminal does need permission to use Bluetooth (on a Mac:
System Settings, Privacy & Security, Bluetooth).

## Co-driver

- Fix the screen firmly, where it does not hide the road or cover an airbag. Check what your country allows.
- Choose the face, brightness and shift light before you set off. The buttons lock above 5 km/h.
- Head-up mirrors the picture. Lay the screen flat under the windscreen at night.
- The shift light starts at a typical limit for the fuel. Set it to the one in your car's handbook.
- Its warnings come from what the car shares. They do not replace the car's own warning lights.

## When it does not work

| What you see | Try |
|---|---|
| No adapter found | Check that its light is on. Pair it again. Move closer. |
| The adapter is not answering | Unplug it, wait ten seconds, plug it back in. Close any phone app using it: most adapters talk to one device at a time. |
| The car is not answering | Turn the ignition fully on, not just to accessories. |
| Does not understand ATH1 | This copy of the chip is too limited for a scan. Another adapter is needed. |
| This scan ended early | What was read is saved. Run it again. |
| The other computers were not asked | This adapter cannot ask one computer at a time. The engine is still read. |
| Some readings are missing between scans | Common with low-cost adapters. The notes at the end of the report say which questions failed. |

## Afterwards

Unplug the adapter. The port stays powered with the car off, so it can slowly drain the battery.

A saved scan does not contain your VIN unless you used `--vin`. It does contain readings such as distance
since faults were cleared. `scans/` is ignored by git for that reason.
