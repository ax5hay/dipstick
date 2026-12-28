/* What the page knows: the car now, or a recording at one moment. Every view reads from here, so none can disagree. */
import { READINGS, derive, explain, fmt, limits, show } from "./meaning.js";
import { Series, at, duration, parse } from "./session.js";
import { load } from "./dom.js";

export const live = { series: new Series(), status: "waiting", message: "", faults: {}, rate: null, simulated: false, checkup: null };
export const past = { series: null, name: null, t: 0, playing: false, speed: 1 };
export const page = { source: "live", recordings: [], red: load("red", null) };

export const series = () => page.source === "past" && past.series ? past.series : live.series;
export const now = () => page.source === "past" ? past.t : Infinity;
export const get = name => at(series(), name, now());
/* The link is down, so the last values are history and must not look current. */
export const stale = () => page.source === "live" && live.status !== "live";
export const current = name => stale() ? null : get(name);
export const names = () => Object.keys(series().t).filter(n => n !== "Fault codes");
export const span = () => { const s = series(); return Number.isFinite(s.start) ? [s.start, Math.max(s.end, s.start + 30)] : null; };

export function codes() {
  if (page.source === "live") return [...new Set(Object.values(live.faults).flatMap(x => x ?? []))].sort();
  const c = get("Fault codes"); return c ? c.split(", ") : [];
}
/* Whether every kind of fault code was answered. Without this, silence would look like "none". */
export const faultsKnown = () => page.source === "live" ? Object.values(live.faults).length > 0 && Object.values(live.faults).every(Array.isArray) : get("Fault codes") !== null || get("Stored fault count") === 0;
export const red = () => limits(get, page.red);

/* "boost" is worked out from two readings, and is used like one. */
export const number = (name, from = get) => name === "boost" ? derive(from).boost : from(name);
export const label = name => name === "boost" ? "Boost" : READINGS[name]?.label ?? name;
export const unit = name => name === "boost" ? "bar" : READINGS[name]?.units?.(get(name) ?? 0) ?? READINGS[name]?.unit ?? series().unit[name] ?? "";
export const text = name => { const v = number(name); return name === "boost" ? v === null ? "–" : fmt(v, 2) : show(name, v); };
export function says(name) {
  if (name !== "boost") return explain(name, get);
  const v = number("boost"); return v === null ? ["", ""] : ["", v < .08 ? "Resting. Normal at idle." : v < .6 ? "Pushing in extra air." : "Packing in a lot of extra air."];
}

/* ---------- the car, as it speaks ---------- */
export function listen(changed) {
  const source = new EventSource("/events");
  source.onmessage = e => {
    const m = JSON.parse(e.data), before = live.checkup?.status;
    Object.assign(live, { status: m.status, message: m.message, faults: m.faults, rate: m.reads_per_second, simulated: m.simulated, checkup: m.checkup });
    if (m.history) { live.series = new Series(); for (const [n, points] of Object.entries(m.history)) for (const [t, v] of points) live.series.add(t, n, v, m.readings[n]?.unit ?? ""); }
    for (const [n, r] of Object.entries(m.readings)) if (live.series.last(n)?.[0] !== r.at) live.series.add(r.at, n, r.value, r.unit);
    changed({ first: Boolean(m.history), checked: before !== "done" && m.checkup?.status === "done" });
  };
  source.onerror = () => { live.status = "lost"; live.message = "dipstick has stopped on this computer. Start it again to carry on."; changed({}); };
}
export async function ask(path) { const r = await fetch(path); if (!r.ok) throw new Error(`${path} answered ${r.status}`); return r.json(); }
export const tell = body => fetch("/checkup", { method: "POST", headers: { "X-Dipstick": "1" }, body: JSON.stringify(body) }).then(r => r.ok, () => false);

/* ---------- recordings ---------- */
export async function open(name) { const r = await fetch(`/recordings/${name}`); past.series = parse(await r.text()); past.name = name; past.t = past.series.start + Math.min(6, duration(past.series) / 2); page.source = "past"; play(true); }
export function play(on) { if (on && past.t >= past.series.end) past.t = past.series.start; past.playing = on; }
export const seek = part => { past.t = past.series.start + part * duration(past.series); };
export function advance(dt) { if (page.source !== "past" || !past.playing) return; past.t += dt * past.speed; if (past.t >= past.series.end) { past.t = past.series.end; past.playing = false; } }
