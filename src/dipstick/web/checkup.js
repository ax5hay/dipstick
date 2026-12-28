/* The full check-up: start it, follow it, and read what it found. */
import { ask, current, get, label, live, page, tell } from "./data.js";
import { button, make, put } from "./dom.js";
import { fmt } from "./meaning.js";
import { title } from "./session.js";
import { computers, faults, options, phases } from "./result.js";

const STEPS = [["standard", "Standard readings", "Fault codes and everything every car must answer"], ["more", "Self-tests", "The car's own test results and snapshots"], ["computers", "Every computer", "Who they are, and the faults each one holds"], ["adapter", "This adapter", "What it can really do"], ["idle", "At idle", "Readings with the engine idling"], ["fast", "At 2,500 rpm", "Readings while you hold the accelerator"]];
const PARTS = ["Faults", "Computers", "What you can do", "Idle and 2,500 rpm", "Not found out"];

export class CheckupView {
  title = "Check-up";
  constructor() {
    this.result = null; this.shown = ""; this.tab = 0; this.makes = {}; this.saved = [];
    this.el = make("div", "view checkup"); this.fetch();
  }
  async fetch() { try { [this.makes, this.saved] = await Promise.all([ask("/makes"), ask("/checkups")]); this.shown = ""; } catch { /* the page still works without the lists */ } }
  async finished() { try { this.result = await ask("/checkup"); this.tab = 0; } catch { this.result = null; } this.shown = ""; this.fetch(); this.refresh(); }
  get busy() { return live.checkup && live.checkup.status !== "done"; }
  refresh() {
    const want = this.busy ? "running" : this.result ? "result" : "start"; if (this.shown !== want) { this.shown = want; this.el.dataset.state = want; ({ running: () => this.layRunning(), result: () => this.layResult(), start: () => this.layStart() })[want](); }
    if (want === "running") this.follow(); if (want === "start") { const ready = live.status === "live"; this.go.disabled = !ready; put(this.why, ready ? page.source === "past" ? "This checks the connected car, not the recording." : "" : "Connect the car first: adapter in, ignition on."); }
  }
  steps() { return make("ol", "steps", ...STEPS.map(([id, name, about]) => { const li = make("li", "", make("b", "", name), make("span", "", about)); li.dataset.step = id; return li; })); }

  layStart() {
    const pick = (text, control) => make("label", "", text, control), make_ = make("select"), model = make("select"), year = make("input"), deep = make("input"); year.type = "number"; year.min = 1996; year.max = 2030; year.placeholder = "Optional"; deep.type = "checkbox";
    const fill = (s, first, list) => s.replaceChildren(new Option(first, ""), ...list.map(n => new Option(n, n))), models = () => { const list = this.makes[make_.value] ?? []; fill(model, "Any model", list); model.disabled = !list.length; };
    fill(make_, "Any make", Object.keys(this.makes)); models(); make_.addEventListener("change", models);
    this.why = make("p", "hint"); this.go = button("act", "Start the check-up", async () => { this.go.disabled = true; if (!await tell({ do: "start", make: make_.value, model: model.value, year: year.value, deep: deep.checked })) put(this.why, "It did not start. Check the car's year, then try again."); });
    const old = this.saved.length ? [make("h2", "", "Earlier check-ups"), make("div", "scroll earlier", ...this.saved.map(n => button("", title(n), async () => { try { this.result = await ask(`/checkups/${n}`); this.tab = 0; this.refresh(); } catch { put(this.why, "That check-up could not be opened."); } })))] : [];
    this.el.replaceChildren(make("section", "side", make("h1", "", "Check the whole car"), make("p", "", "It only asks questions. Nothing in the car is changed. Allow a few minutes, parked, in neutral with the handbrake on."), make("form", "", pick("Make", make_), pick("Model", model), pick("Year", year), make("label", "tick", deep, "Search every address. Finds more computers, takes longer.")), this.go, this.why), make("section", "main", make("h2", "", "What it does"), this.steps(), ...old));
  }

  layRunning() {
    this.list = this.steps(); this.head = make("h1"); this.say = make("p"); this.fill = make("i"); this.count = make("small"); this.bar = make("div", "progress", this.fill);
    this.needle = make("b"); this.band = make("u"); this.rpm = make("output"); this.goal = make("p", "goal", make("span", "", this.rpm, " rpm"), make("i", "bar", this.band, this.needle), make("small")); this.skip = button("quiet", "Skip this step", () => tell({ do: "skip" })); this.stop = button("quiet", "Stop the check-up", () => tell({ do: "stop" }));
    this.el.replaceChildren(make("section", "side", this.list), make("section", "main now", this.head, this.say, this.bar, this.count, this.goal, make("div", "row", this.skip, this.stop)));
  }
  follow() {
    const c = live.checkup, asking = c.status === "asking", at = STEPS.findIndex(([id]) => !c.finished.includes(id));
    [...this.list.children].forEach((li, i) => { li.className = c.finished.includes(STEPS[i][0]) ? "done" : i === at ? "at" : ""; if (i === at) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current"); });
    this.goal.hidden = this.skip.hidden = !asking; this.bar.hidden = this.count.hidden = asking || !(c.total > 1);
    if (asking) {
      const [lo, hi] = c.rpm, top = Math.max(4000, hi * 1.2), v = current("Engine speed"), cold = get("Coolant temperature"); put(this.head, c.request); put(this.rpm, v === null ? "–" : fmt(Math.round(v / 10) * 10)); this.band.style.left = `${lo / top * 100}%`; this.band.style.right = `${100 - hi / top * 100}%`; this.needle.style.left = `${Math.min(100, (v ?? 0) / top * 100)}%`;
      const inside = v !== null && v >= lo && v <= hi; this.goal.dataset.in = inside; put(this.goal.lastChild, inside ? "Hold it there" : v === null ? "The engine speed has not arrived yet" : v < lo ? "A little more" : "A little less");
      put(this.say, c.pace === "fast" && cold !== null && cold < 60 ? `It goes on by itself when the needle is in the band. The coolant is only at ${fmt(cold)} °C, so letting it warm up first is kinder to the engine.` : "It goes on by itself when the needle is in the band.");
    } else { put(this.head, c.status === "waiting" ? "The adapter went quiet" : STEPS[at]?.[1] ?? "Finishing"); put(this.say, c.status === "waiting" ? `Everything so far is kept, and it carries on when the adapter is back. ${c.label ?? ""}` : c.label ?? ""); if (c.total) this.fill.style.width = `${Math.round(c.done / c.total * 100)}%`; put(this.count, `${c.done ?? 0} of ${c.total ?? 0}`); }
  }

  sheet(tab) {
    const r = this.result, body = []; const row = (cls, ...cells) => make("div", `line ${cls}`, ...cells);
    if (tab === 0) { const list = faults(r); if (list.length) body.push(...list.map(f => row("fault", make("b", "", f.code), make("span", "what", make("em", "", f.about), f.first), make("span", "", f.where), make("span", f.state === "Present now" ? "bad" : "", f.state + (f.light ? ". Warning light on" : ""))))); else body.push(make("p", "empty", r.summary)); if (r.freeze_frame) body.push(make("h2", "", `When ${r.freeze_frame.code} was stored`), make("dl", "facts wide", ...r.freeze_frame.readings.map(x => make("div", "", make("dt", "", label(x.name)), make("dd", "", `${typeof x.value === "number" ? fmt(x.value, Number.isInteger(x.value) ? 0 : 1) : x.value} ${x.unit}`))))); }
    if (tab === 1) for (const c of computers(r)) { body.push(row("computer", make("b", "", c.name), make("span", "", c.part || "Did not give a part number"), make("span", "", `Address ${c.address}`), make("span", c.mood, c.faults))); if (c.readings.length) body.push(make("dl", "facts wide", ...c.readings.map(x => make("div", "", make("dt", "", x.name), make("dd", "", `${typeof x.value === "number" ? fmt(x.value, Number.isInteger(x.value) ? 0 : 1) : x.value} ${x.unit}`))))); }
    if (tab === 1 && !r.computers.length) body.push(make("p", "empty", "No computer could be asked on its own."));
    if (tab === 2) { const o = options(r); for (const [name, list] of [["Works on this car", o.ready], ["Possible, but not tried", o.untested], ["Not available now", o.missing]]) if (list.length) body.push(make("h2", "", name), ...list.map(x => row("option", make("b", "", x.title), make("span", "", x.why)))); if (o.later.length) body.push(make("h2", "", "Planned, not built yet"), make("p", "", `${o.later.join(". ")}.`)); }
    if (tab === 3) { const list = phases(r); if (list.length) body.push(row("phase top", make("b", "", "Reading"), make("span", "", "Idle"), make("span", "", "2,500 rpm"), make("span", "", "")), ...list.map(p => { const d = Number.isInteger(p.idle) && Number.isInteger(p.fast) ? 0 : 1; return row("phase", make("b", "", label(p.name)), make("span", "", fmt(p.idle, d)), make("span", "", fmt(p.fast, d)), make("span", "", p.unit)); })); else body.push(make("p", "empty", "These readings were skipped.")); }
    if (tab === 4) body.push(...(r.missing.length ? r.missing.map(m => make("p", "", m)) : [make("p", "empty", "Everything it asked was answered.")]));
    return make("div", "scroll", ...body);
  }
  layResult() {
    const r = this.result, bad = faults(r).length > 0, tabs = make("div", "seg", ...PARTS.map((t, i) => { const n = i === 0 ? faults(r).length : i === 1 ? r.computers.length : i === 4 ? r.missing.length : 0, b = button("", n ? `${t} ${n}` : t, () => { this.tab = i; this.layResult(); }); b.setAttribute("aria-pressed", i === this.tab); return b; }));
    const [, headline, more] = r.summary.match(/^(.*?)(?::|\.)\s*(.*)$/s) ?? [null, r.summary, ""];
    const tests = r.readiness.length ? `${r.readiness.filter(t => t.ready).length} of ${r.readiness.length} self-tests finished` : "The car did not say if its self-tests are finished";
    this.el.replaceChildren(make("section", `side say ${bad ? "bad" : ""}`, make("h1", "", headline), more ? make("p", "", more) : null, r.ended_early ? make("p", "", `Not complete. ${r.ended_early}`) : null, make("dl", "facts", ...[["Taken", new Date(r.taken_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })], ["Car", r.simulated ? "Simulated" : r.profile ? `${r.profile.make} ${r.profile.model}`.trim() : "No make chosen"], ["Network", r.standard?.adapter.protocol || "Unknown"], ["Adapter", r.abilities?.identity || "Unknown"]].map(([k, v]) => make("div", "", make("dt", "", k), make("dd", "", v)))), make("p", "", `${tests}.`), button("act", "New check-up", () => { this.result = null; this.refresh(); })), make("section", "main", tabs, this.sheet(this.tab)));
  }
}
