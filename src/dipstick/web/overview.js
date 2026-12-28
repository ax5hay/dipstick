/* The engine, the one thing worth knowing now, and the eight parts it can show. */
import { codes, current, faultsKnown, get, label, live, names, now, number, page, says, series, span, stale, text, unit } from "./data.js";
import { button, make, put, svg } from "./dom.js";
import { Engine, SCALE, heat } from "./engine.js";
import { PARTS, derive, describe, fmt, verdict } from "./meaning.js";
import { linePath } from "./session.js";

export const tint = name => { const v = number(name), s = /Coolant/.test(name) ? SCALE.coolant : /Oil/.test(name) ? SCALE.oil : /Exhaust|filter/.test(name) ? SCALE.exhaust : null; return s && v !== null ? heat(v, s).getStyle() : name === "boost" ? "var(--hot)" : "var(--ink)"; };

export class Overview {
  title = "Engine";
  constructor(openCheckup) {
    this.part = "all"; this.rows = {};
    this.head = make("h1"); this.advice = make("p"); this.fault = button("fault", "", openCheckup); this.facts = make("dl", "facts");
    this.whole = make("section", "say", this.head, this.advice, this.fault, this.facts);
    this.about = make("p", "about"); this.value = make("output"); this.unit = make("small"); this.words = make("p", "words"); this.chart = svg("svg", { class: "spark", preserveAspectRatio: "none", "aria-hidden": "true" }); this.rest = make("dl", "facts"); this.name = make("h1");
    this.detail = make("section", "say", button("back", "Back to the whole engine", () => this.choose("all")), this.name, this.about, make("p", "lead", this.value, this.unit), this.words, this.chart, this.rest);
    this.canvas = make("canvas"); this.canvas.setAttribute("aria-hidden", "true");
    const list = make("nav", "parts"); list.setAttribute("aria-label", "Parts of the engine");
    for (const [name, p] of Object.entries(PARTS)) { const v = make("b"), u = make("small"), b = button("", "", () => this.choose(this.part === name ? "all" : name)); b.append(make("span", "", p.title), v, u); list.append(b); this.rows[name] = { b, v, u }; }
    this.el = make("div", "view overview", make("div", "side", this.whole, this.detail), this.stage = make("div", "engine", make("div", "livery"), this.canvas), list);
    this.engine = new Engine(this.canvas, part => this.choose(part)); this.engine.theme("race"); this.choose("all");
  }
  resize() { if (this.canvas.clientWidth) this.engine.resize(); }
  choose(name) {
    this.part = name; this.engine.focus(name); const whole = name === "all"; this.whole.hidden = !whole; this.stage.classList.toggle("close", !whole); this.detail.hidden = whole;
    for (const [n, { b }] of Object.entries(this.rows)) b.setAttribute("aria-pressed", n === name);
    if (!whole) { const p = PARTS[name]; put(this.name, p.title); put(this.about, describe(name, get)); this.rest.replaceChildren(...p.rest.filter(r => get(r) !== null).map(r => { const d = make("div", "", make("dt", "", label(r)), make("dd")); d.dataset.name = r; return d; })); }
    this.refresh();
  }
  refresh() {
    const found = codes(); let [mood, head, advice] = verdict(get, found);
    if (stale()) [mood, head, advice] = live.status === "connecting" || live.status === "waiting" ? ["", "Listening for the car", "Keep the ignition on."] : live.status === "off" ? ["", "No car is connected", "Open a recording, or start dipstick with the adapter plugged in."] : ["bad", "The adapter went quiet", `Trying again. ${live.message}`];
    this.whole.className = `say ${mood}`; put(this.head, head); put(this.advice, advice);
    put(this.fault, found.length ? `${found.length} fault code${found.length === 1 ? "" : "s"}: ${found.join(", ")}` : faultsKnown() ? "No engine fault codes" : "Fault codes not read yet"); this.fault.dataset.mood = found.length ? "bad" : faultsKnown() ? "good" : "";
    const s = series(), start = span(), used = s.litres(now()), warm = s.first("Coolant temperature"), facts = [];
    if (warm !== null) facts.push(["Coolant since the start", `${fmt(warm)} to ${text("Coolant temperature")} °C`]);
    if (s.t["Fuel rate"]) facts.push(["Fuel used", used < 1 ? `${fmt(used * 1000)} ml` : `${fmt(used, 2)} litres`]);
    if (start) facts.push([page.source === "past" ? "Length" : "Watching for", `${fmt((start[1] - start[0]) / 60)} min`]);
    const has = names(); for (const n of ["Engine load", "Road speed", "Fuel level", "Intake air temperature"]) if (has.includes(n)) facts.push([label(n), stale() ? "–" : `${text(n)} ${unit(n)}`]);
    if (page.source === "live" && live.rate) facts.push(["Readings a second", fmt(live.rate, 1)]);
    if (this.facts.children.length !== facts.length) this.facts.replaceChildren(...facts.map(() => make("div", "", make("dt"), make("dd")))); facts.forEach(([k, v], i) => { put(this.facts.children[i].firstChild, k); put(this.facts.children[i].lastChild, v); });
    for (const [n, { b, v, u }] of Object.entries(this.rows)) { const lead = PARTS[n].lead; b.hidden = number(lead) === null; put(v, text(lead)); put(u, unit(lead)); b.style.setProperty("--tint", tint(lead)); }
    if (this.part !== "all") {
      const lead = PARTS[this.part].lead; put(this.value, text(lead)); put(this.unit, unit(lead)); put(this.words, says(lead)[1] || "This car does not share this reading.");
      for (const d of this.rest.children) put(d.lastChild, `${text(d.dataset.name)} ${unit(d.dataset.name)}`);
      const raw = lead === "boost" ? "Intake manifold pressure" : lead, w = this.chart.clientWidth, h = this.chart.clientHeight; if (w && start) { this.chart.setAttribute("viewBox", `0 0 ${w} ${h}`); const line = svg("path", { d: linePath(s, raw, start[0], start[1], w, h) }); line.style.stroke = tint(lead); this.chart.replaceChildren(line); }
    }
    const x = derive(current);
    this.engine.set({ rpm: current("Engine speed") ?? 0, boost: x.boost ?? 0, torque: current("Torque delivered"), coolant: get("Coolant temperature"), oil: get("Oil temperature"), exhaust: x.exhaust, filter: x.filter, air: get("Intake air temperature"), volts: current("Control module voltage") });
  }
  frame(dt) { this.engine.frame(dt); }
}
