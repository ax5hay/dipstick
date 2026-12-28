/* A full-screen view for a phone or tablet on the dash: large gauges, and words only when they matter. */
import { codes, current, get, label, live, now, number, page, red, series, stale, text, unit } from "./data.js";
import { button, keep, load, make, put, svg } from "./dom.js";
import { Trip, lamps, note, revColor } from "./drive.js";
import { fmt } from "./meaning.js";
import { tint } from "./overview.js";

const LAMPS = 24, FROM = -210, TURN = 240, R = 200, MOVING = 5;
const spot = (f, r) => { const a = (FROM + f * TURN) * Math.PI / 180; return [Math.cos(a) * r, Math.sin(a) * r]; };
const arc = (a, b, r) => { const [x1, y1] = spot(a, r), [x2, y2] = spot(b, r); return `M${x1},${y1}A${r},${r} 0 ${(b - a) * TURN > 180 ? 1 : 0} 1 ${x2},${y2}`; };

class Gauge {
  constructor({ name, min = 0, max, step, red: hot = null, k = 1, big, digits = 0 }) {
    this.o = { name, min, max, k, digits }; this.shown = null; this.peak = null; const g = this.el = svg("svg", { viewBox: "-236 -232 472 372", class: "gauge", role: "img", "aria-label": label(name) }), f = v => (v - min) / (max - min);
    g.append(svg("path", { class: "track", d: arc(0, 1, R) })); if (hot !== null) g.append(svg("path", { class: "redline", d: arc(f(hot), 1, R) }));
    this.fill = svg("path", { class: "fill", pathLength: 1, d: arc(0, 1, R) }); g.append(this.fill);
    for (let v = min; v <= max + 1e-6; v += step / 2) { const main = Math.abs((v - min) / step % 1) < 1e-6 || Math.abs((v - min) / step % 1 - 1) < 1e-6, [x1, y1] = spot(f(v), R - 18), [x2, y2] = spot(f(v), R - (main ? 36 : 27)); g.append(svg("line", { class: main ? "tick main" : "tick", x1, y1, x2, y2 })); if (main) { const [x, y] = spot(f(v), R - 60); g.append(svg("text", { class: "figure", x, y: y + 9 }, String(+v.toFixed(2)))); } }
    this.mark = svg("path", { class: "peak" }); this.needle = svg("path", { class: "needle", d: `M${R - 78},-4L${R + 9},-2.5V2.5L${R - 78},4Z` }); g.append(this.mark, this.needle);
    this.value = svg("text", { class: "value", y: 32 }); this.say = svg("text", { class: "name", y: 72 }, big ? "km/h" : `${label(name)}, ${unit(name)}`); g.append(this.value, this.say); this.big = big;
  }
  move(dt) {
    const { name, min, max, k, digits } = this.o, v = number(name, current); this.el.classList.toggle("unknown", v === null); put(this.value, this.big ? text1(this.big) : v === null ? "–" : fmt(v, digits)); if (v === null) { this.shown = null; this.fill.style.strokeDasharray = "0 2"; return; }
    this.shown = this.shown === null ? v : this.shown + (v - this.shown) * Math.min(1, dt * 7); const f = Math.max(0, Math.min(1, (this.shown * k - min) / (max - min))); this.fill.style.strokeDasharray = `${f} 2`; const colour = name === "Engine speed" ? revColor(this.shown / red().red) : tint(name); this.fill.style.stroke = colour; this.needle.style.setProperty("--rev", name === "Engine speed" ? colour : "#fff"); this.needle.setAttribute("transform", `rotate(${FROM + f * TURN})`);
    if (this.peak === null || f >= this.peak.f) this.peak = { f, age: 0 }; else if ((this.peak.age += dt) > 6) this.peak.f = Math.max(f, this.peak.f - dt * .3); this.mark.setAttribute("d", `M${spot(this.peak.f, R - 14).join()}L${spot(this.peak.f, R + 14).join()}`);
  }
}
const text1 = name => { const v = current(name); return v === null ? "–" : fmt(v); };

const FACES = [
  { name: "Drive", gauges: r => [{ name: "Engine speed", max: r.top / 1000, step: 1, red: r.red / 1000, k: .001, big: "Road speed" }], stats: ["Coolant temperature", "Oil temperature", "boost", "Fuel rate"] },
  { name: "Boost", gauges: () => [{ name: "boost", max: 2, step: .5, digits: 2 }], stats: ["Engine speed", "Engine load", "Intake air temperature", "Torque delivered", "Throttle position"] },
  { name: "Heat", gauges: () => [{ name: "Coolant temperature", min: 20, max: 140, step: 20, red: 115 }, { name: "Oil temperature", min: 20, max: 160, step: 20, red: 135 }], stats: ["Exhaust temperature 1", "Particulate filter temperature 1", "Intake air temperature", "Control module voltage"] },
  { name: "Trip", gauges: () => [], stats: [] },
];

export class CoDriver {
  constructor(leave) {
    this.trip = new Trip(); this.face = load("face", 0) % FACES.length; this.mirror = false; this.dim = false; this.said = ""; this.since = 0;
    this.lamps = make("div", "lamps", ...Array.from({ length: LAMPS }, (_, i) => { const l = make("i"); l.style.setProperty("--c", i < LAMPS * .5 ? "var(--good)" : i < LAMPS * .8 ? "var(--warm)" : "var(--bad)"); return l; })); this.lamps.setAttribute("aria-hidden", "true");
    this.stage = make("div", "face"); this.head = make("strong"); this.say = make("span"); this.word = make("div", "word", this.head, this.say); this.word.setAttribute("role", "status");
    this.tabs = make("div", "seg", ...FACES.map((f, i) => button("", f.name, () => this.show(i)))); this.limit = make("output");
    const step = d => () => { page.red = Math.max(2500, Math.min(12000, red().red + d)); keep("red", page.red); this.show(this.face); };
    this.flip = button("quiet", "Head-up", () => { this.mirror = !this.mirror; this.dress(); }); this.flip.title = "Mirrors the picture, to reflect in the windscreen at night"; this.night = button("quiet", "Dim", () => { this.dim = !this.dim; this.dress(); });
    const less = button("quiet", "−", step(-250)), more = button("quiet", "+", step(250)); less.setAttribute("aria-label", "Shift light earlier"); more.setAttribute("aria-label", "Shift light later");
    this.bar = make("div", "controls", this.tabs, make("div", "limit", less, make("span", "", "Shift light at ", this.limit), more), this.flip, this.night, button("quiet", "Close", leave)); this.lock = make("p", "locked", "Buttons are locked while the car moves");
    this.el = make("div", "codriver", this.lamps, this.stage, this.word, this.bar, this.lock); this.el.hidden = true;
    let down = null; this.el.addEventListener("pointerdown", e => { down = e.target.closest("button") ? null : e.clientX; }); this.el.addEventListener("pointerup", e => { if (down !== null && Math.abs(e.clientX - down) > 60 && !this.moving) this.show(this.face + (e.clientX < down ? 1 : -1) * (this.mirror ? -1 : 1)); down = null; });
    addEventListener("keydown", e => { if (this.el.hidden || this.moving) return; if (e.key === "ArrowRight") this.show(this.face + 1); if (e.key === "ArrowLeft") this.show(this.face - 1); if (e.key === "Escape") leave(); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden && !this.el.hidden) this.awake(); });
  }
  get moving() { return page.source === "live" && (current("Road speed") ?? 0) > MOVING; }
  open() { this.el.hidden = false; this.show(this.face); this.dress(); this.awake(); if (navigator.userActivation?.isActive) document.documentElement.requestFullscreen?.().catch(() => {}); }
  close() { this.el.hidden = true; this.lockScreen?.release().catch(() => {}); this.lockScreen = null; if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }
  async awake() { try { this.lockScreen = await navigator.wakeLock?.request("screen"); } catch { /* the phone may refuse when its battery is low */ } }
  dress() { this.el.classList.toggle("mirror", this.mirror); this.el.classList.toggle("dim", this.dim); this.flip.setAttribute("aria-pressed", this.mirror); this.night.setAttribute("aria-pressed", this.dim); }
  show(i) {
    this.face = (i + FACES.length) % FACES.length; keep("face", this.face); const f = FACES[this.face], r = red(); [...this.tabs.children].forEach((b, n) => b.setAttribute("aria-pressed", n === this.face)); put(this.limit, fmt(r.red));
    this.gauges = f.gauges(r).filter(g => number(g.name) !== null || g.big).map(g => new Gauge(g)); this.stats = f.stats.filter(n => number(n) !== null).slice(0, 4).map(n => { const v = make("b"), u = make("small"); return { n, v, u, el: make("div", "stat", make("span", "", label(n)), make("p", "", v, u)) }; });
    this.stage.dataset.gauges = this.gauges.length; this.stage.className = `face ${f.name.toLowerCase()}`; this.trips = null;
    if (f.name === "Trip") { this.trips = ["Distance", "Average", "Fuel used", "Time"].map(n => { const v = make("b"), u = make("small"); return { v, u, el: make("div", "stat", make("span", "", n), make("p", "", v, u)) }; }); this.stage.replaceChildren(...this.trips.map(t => t.el), button("quiet reset", "Start a new trip", () => { this.trip = new Trip(); })); }
    else this.stage.replaceChildren(make("div", "column", ...this.stats.slice(0, 2).map(s => s.el)), make("div", "gauges", ...this.gauges.map(g => g.el)), make("div", "column", ...this.stats.slice(2).map(s => s.el)));
    this.key = this.have(); this.refresh();
  }
  have() { const f = FACES[this.face]; return [...f.stats, ...f.gauges(red()).map(g => g.name)].filter(n => number(n) !== null).join() + red().top; }
  track() { const s = series(), t = page.source === "past" ? now() : s.end; if (Number.isFinite(t)) { if (this.of !== s) { this.of = s; this.trip = new Trip(); } this.trip.add(t, current("Road speed"), current("Fuel rate")); } }
  refresh() {
    if (this.have() !== this.key) { this.show(this.face); return; }
    for (const s of this.stats) { put(s.v, stale() ? "–" : text(s.n)); put(s.u, unit(s.n)); s.el.style.setProperty("--tint", tint(s.n)); }
    if (this.trips) { const t = this.trip, set = (i, v, u) => { put(this.trips[i].v, v); put(this.trips[i].u, u); }; set(0, fmt(t.km, 1), "km"); set(1, t.per100 === null ? "–" : fmt(t.per100, 1), "L/100 km"); set(2, t.litres === null ? "–" : fmt(t.litres, 2), "litres"); set(3, `${Math.floor(t.seconds / 3600)}:${String(Math.floor(t.seconds / 60) % 60).padStart(2, "0")}`, "h:min"); }
    const n = stale() ? { level: "wait", head: live.status === "off" ? "No car is connected" : "Waiting for the car", say: live.message || "Keep the ignition on." } : note(get, codes()), key = n ? n.level + n.head.replace(/[\d.]+/g, "") : "";
    if (key !== this.said) { this.said = key; this.since = performance.now(); } const loud = n && (n.level === "stop" || n.level === "warn" && performance.now() - this.since < 7000);
    this.word.hidden = !n; this.word.className = `word ${n?.level ?? ""} ${loud ? "loud" : ""}`; if (n) { put(this.head, n.head); put(this.say, n.say); } this.bar.hidden = this.moving; this.lock.hidden = !this.moving;
  }
  frame(dt) { for (const g of this.gauges) g.move(dt); const { lit, flash } = lamps(current("Engine speed"), red().red), on = Math.round(lit * LAMPS); if (on !== this.on) { this.on = on; [...this.lamps.children].forEach((l, i) => l.classList.toggle("on", i < on)); } this.lamps.classList.toggle("flash", flash); }
}
