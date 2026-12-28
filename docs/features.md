# Features

What dipstick does now, what each part has been tried on, and what is planned. The changelog says when each arrived.

**Tried on:** *real* means one real car, or a recording of it: a 1.5 turbo diesel, parked, through a low-cost Bluetooth LE
adapter. *Simulated* means made-up cars and recordings only.

## Works now

### The check-up

| Feature | Tried on |
|---|---|
| Finds every computer that answers, with its part number and software | Simulated |
| Fault codes from each computer: present now, stored, or seen once | Simulated |
| Engine fault codes: stored, pending and permanent | Real |
| About 130 common codes in plain words, with where to look first. A code it does not know gets no guess | Simulated |
| What the engine was doing when a fault was stored | Simulated |
| Self-tests: which have finished, and their results | Simulated |
| Readings at idle and at 2,500 rpm, side by side. It shows the engine speed and goes on by itself when you hold it | Simulated |
| What can be done on this car with this adapter, each with its reason | Simulated |
| What could not be found out, and why | Simulated |
| Skip a step, stop and keep what was found, or carry on after the link drops | Simulated |
| Makers' own readings for Ford, Honda, Hyundai, Tata, Toyota Corolla and Volkswagen Golf | Simulated |
| Runs on the live page or in the terminal, and is saved to read again later | Simulated |

### The live page

| Feature | Tried on |
|---|---|
| Every reading the car gives, each with what it means and its usual range | Real |
| The one thing worth knowing now, in a sentence | Real |
| A moving 3D engine: speed, boost, heat and oil follow the car. Eight parts to look at closely | Real |
| Trends: up to four readings over time, with one shared moment | Simulated |
| Recordings: every session is kept, and can be played again at up to 16 times the speed | Real |
| Reconnects by itself when the link drops. Old values are never shown as current | Simulated |

### Three views of it

| View | What it is |
|---|---|
| **Cockpit** | A carbon dashboard with five live dials around one large display. A gear train turns behind the rev counter |
| **Simple** | The same screens and the same data without the dashboard, dark or light. Works in small windows |
| **Co-driver** | Full screen for a device on the dash: large gauges, and words only when they matter |

In all three, the rev colour goes from blue through green and amber to red as the engine nears its limit. Cockpit and
Simple also have a row of lights that does the same.

Co-driver has four faces (Drive, Boost, Heat, Trip), a shift light with a limit you set, peak marks on the gauges, a
mirrored head-up picture for the windscreen, and a dim setting. A hot engine or a new fault takes over the screen. Its
buttons are locked while the car moves. All of it has been tried on simulated cars only.

### Cars, adapters and computers

| Feature | Tried on |
|---|---|
| Diesel cars | Real |
| Petrol cars | Simulated |
| CAN cars with short addresses | Real |
| CAN cars with long addresses, and cars from before CAN (SAE J1850, ISO 9141, ISO 14230) | Simulated |
| Bluetooth LE adapters | Real |
| USB and classic Bluetooth adapters | Simulated |
| A test of what the adapter can really do | Simulated |
| macOS | Real |
| Windows and Linux | Automatic tests only |
| Four made-up cars to try everything on: `diesel`, `petrol`, `modern`, `old` | |

### Private

- Nothing leaves the computer. The page answers this computer only.
- The VIN and serial numbers are not read unless you add `--vin`.
- It only reads. A list of allowed questions is checked before every one is sent.

## Planned

Nothing here works yet.

- **A phone app**, with Co-driver, that connects to the adapter by itself. Until then the page runs on the computer the
  adapter is connected to.
- **A window of its own** on the laptop, instead of a page in the browser.
- **Care:** clear fault codes, oil and service reset, register a new battery, tyre pressure reset.
- **Mechanic:** clear brake, airbag and steering codes. Test fans, pumps, injectors, lamps and windows. Clean the soot
  filter. Parking brake service position, bleeding the ABS, steering angle calibration, injector coding, throttle and
  gearbox learning, cylinder balance.
- **Coding and programming:** hidden features, keys and remotes, new airbag computers, saving and writing engine software.

## Left out on purpose

Changing the mileage, switching off emission controls, and removing an immobiliser.
