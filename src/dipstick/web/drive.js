/* What the co-driver knows: when to speak, when to change gear, and how the trip is going. No drawing here. */
import { derive, verdict } from "./meaning.js";

/* The one thing worth interrupting a driver for, or null. */
export function note(get, codes) {
  if (get("Coolant temperature") === null && get("Engine speed") === null) return { level: "wait", head: "Waiting for the car", say: "Nothing has arrived yet." };
  const [mood, head, say] = verdict(get, codes);
  if (mood === "bad") return { level: /Stop/.test(head) ? "stop" : "warn", head, say };
  return /Easy|filter/.test(head) && derive(get).running ? { level: "tip", head, say } : null;
}

/* How much of the lamp row is lit. It starts at 70% of the limit, so it is dark in normal driving. */
export function lamps(rpm, red) {
  if (rpm === null) return { lit: 0, flash: false };
  return { lit: Math.max(0, Math.min(1, (rpm / red - .7) / .3)), flash: rpm >= red };
}

/* The colour of the rev needle, from how near the limit it is: blue, green, amber, orange, red. */
const REVS = [[0, 47, 155, 255], [.3, 34, 190, 255], [.45, 40, 224, 150], [.62, 255, 190, 40], [.82, 255, 112, 24], [1, 255, 30, 34]];
export function revColor(f) {
  const v = Math.max(0, Math.min(1, f)), i = Math.max(1, REVS.findIndex(s => v <= s[0])), a = REVS[i - 1], b = REVS[i], k = (v - a[0]) / (b[0] - a[0]);
  return `rgb(${[1, 2, 3].map(n => Math.round(a[n] + (b[n] - a[n]) * k)).join(", ")})`;
}

const GAP = 10; // seconds without a reading after which nothing is assumed
export class Trip {
  constructor() { this.km = 0; this.litres = null; this.seconds = 0; this.last = null; }
  add(t, speed, rate) {
    const p = this.last, dt = p ? t - p.t : 0;
    if (dt > 0 && dt < GAP) {
      if (speed !== null && p.speed !== null) this.km += (speed + p.speed) / 2 * dt / 3600;
      if (rate !== null && p.rate !== null) this.litres = (this.litres ?? 0) + (rate + p.rate) / 2 * dt / 3600;
      this.seconds += dt;
    }
    if (dt >= 0) this.last = { t, speed, rate };
  }
  get per100() { return this.km < .2 || this.litres === null ? null : this.litres / this.km * 100; }
}
