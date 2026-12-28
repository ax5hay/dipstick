import { makersOwn, meaning } from "./codes.js";

/* Turns a check-up into what the page shows. No drawing here. */
const FAMILY = { P: "Engine or gearbox", C: "Brakes, steering or suspension", B: "Body and comfort", U: "Computers talking to each other" };
const STATE = { now: "Present now", stored: "Happened before", pending: "Seen once, not confirmed" };
export const who = c => c.role || `Computer ${c.address.request}`;

/* Each code once for every computer that reports it, the present ones first. */
export function faults(result) {
  const own = result.computers.flatMap(c => (c.faults ?? []).map(f => ({ code: f.code, where: who(c), state: STATE[f.state] ?? f.state, light: f.warning_light, order: f.state === "now" ? 0 : f.state === "stored" ? 1 : 2 })));
  const said = new Set(own.map(f => f.code));
  for (const [kind, codes] of Object.entries(result.standard?.faults ?? {})) for (const code of codes ?? []) if (!said.has(code)) { said.add(code); own.push({ code, where: "Engine", state: kind === "pending" ? STATE.pending : kind === "permanent" ? "Kept until the car proves it is fixed" : STATE.stored, light: false, order: kind === "pending" ? 2 : 1 }); }
  return own.sort((a, b) => a.order - b.order || a.code.localeCompare(b.code)).map(f => { const m = meaning(f.code), family = FAMILY[f.code[0]] ?? ""; return { ...f, about: m?.what ?? family, first: m ? `Look first at: ${m.first.replace(/^./, c => c.toLowerCase())}.` : makersOwn(f.code) ? "The maker's own code. Its meaning is in the maker's documents." : "Not explained here yet." }; });
}
export const computers = result => result.computers.map(c => ({ name: who(c), address: c.address.request, part: c.identity["Part number"] ?? "", readings: c.readings, faults: c.faults === null ? "Did not say" : c.faults.length ? `${c.faults.length} fault${c.faults.length === 1 ? "" : "s"}` : "No faults", mood: c.faults === null ? "" : c.faults.length ? "bad" : "good" }));
export const options = result => { const later = o => o.why.startsWith("Comes in a later version"); return { ready: result.options.filter(o => o.group === "ready"), untested: result.options.filter(o => o.group === "untested"), missing: result.options.filter(o => o.group === "not here" && !later(o)), later: result.options.filter(later).map(o => o.title) }; };
/* The same reading at rest and at speed, side by side. */
export function phases(result) { const { idle = [], fast = [] } = result.phases, at = new Map(fast.map(r => [r.name, r])); return idle.filter(r => typeof r.value === "number" && at.has(r.name)).map(r => ({ name: r.name, unit: r.unit, idle: r.value, fast: at.get(r.name).value })); }
