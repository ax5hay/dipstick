// The page's logic: what the numbers mean, and moving through a recording. Run with `node --test tests/web/`.
import assert from "node:assert/strict";
import { test } from "node:test";
import { Trip, lamps, note, revColor } from "../../src/dipstick/web/drive.js";
import { makersOwn, meaning } from "../../src/dipstick/web/codes.js";
import { computers, faults, options, phases } from "../../src/dipstick/web/result.js";
import { PARTS, READINGS, SETS, derive, describe, explain, groups, limits, show, verdict } from "../../src/dipstick/web/meaning.js";
import { at, linePath, parse, title } from "../../src/dipstick/web/session.js";

const warm = { "Engine speed": 800, "Coolant temperature": 88, "Oil temperature": 90, "Control module voltage": 14.2, "Intake manifold pressure": 100, "Barometric pressure": 99 };
const car = (changes = {}) => name => ({ ...warm, ...changes })[name] ?? null;
const says = (changes, codes = []) => verdict(car(changes), codes);

test("a healthy warm engine is ready", () => assert.equal(says({})[1], "Warm and ready"));
test("overheating comes before everything else", () => {
  const [mood, head] = says({ "Coolant temperature": 121 }, ["P0401"]);
  assert.equal(mood, "bad"); assert.match(head, /Too hot/);
});
test("fault codes are named", () => assert.match(says({}, ["P0401", "P2002"])[2], /P0401, P2002/));
test("a flat alternator is only a problem while running", () => {
  assert.equal(says({ "Control module voltage": 12.4 })[0], "bad");
  assert.equal(says({ "Control module voltage": 12.4, "Engine speed": 0 })[0], "");
});
test("revving a cold engine is pointed out", () => assert.match(says({ "Engine speed": 3900, "Oil temperature": 40 })[1], /still cold/));
test("so is working a cold turbo hard, and only while it is cold", () => {
  assert.match(says({ "Oil temperature": 48, "Intake manifold pressure": 170 })[1], /still cold/);
  assert.equal(says({ "Intake manifold pressure": 170 })[1], "Pulling hard");
});
test("nothing read yet is not called healthy", () => assert.equal(verdict(() => null, [])[1], "Reading the car"));
test("boost needs both pressures, and is never negative", () => {
  assert.equal(derive(car({ "Barometric pressure": null })).boost, null);
  assert.equal(derive(car({ "Intake manifold pressure": 90 })).boost, 0);
  assert.equal(derive(car({ "Intake manifold pressure": 179 })).boost.toFixed(2), "0.80");
});
test("values are shown in the units people use", () => {
  assert.equal(show("Fuel rail pressure", 30000), "300");
  assert.equal(show("Time since faults cleared", 6000), "100");
  assert.equal(show("Fuel type", "Diesel"), "Diesel"); assert.equal(show("Engine speed", null), "–");
});
test("every reading the page names has words, at both ends of its range", () => {
  const listed = [...SETS.flatMap(s => s[2]), ...Object.values(PARTS).flatMap(p => [p.lead, ...p.rest])].filter(n => n !== "boost");
  for (const name of new Set(listed)) {
    assert.ok(READINGS[name], name);
    const values = READINGS[name].r?.map(v => v / (READINGS[name].k ?? 1)) ?? [0, 255];
    for (const v of values) for (const only of [false, true]) { // with the other readings, and alone
      const said = explain(name, n => n === name ? v : only ? null : car()(n))[1];
      assert.ok(said && !/NaN|undefined|null|Infinity/.test(said), `${name} at ${v}: ${said}`);
    }
  }
});

const rows = [[10, "Engine speed", 800, "rpm"], [12, "Engine speed", 2400, "rpm"], [11, "Oil temperature", 20, "°C"], [10, "Fuel rate", 3.6, "L/h"], [15, "Fuel rate", 3.6, "L/h"], [500, "Fuel rate", 3.6, "L/h"]];
const session = parse(rows.map(r => JSON.stringify(r)).join("\n") + '\n[501, "Engine sp');

test("a line cut short by a flat battery is skipped", () => assert.equal(session.end, 500));
test("a moment shows the newest reading before it", () => {
  assert.equal(at(session, "Engine speed", 11.9), 800); assert.equal(at(session, "Engine speed", 12), 2400);
  assert.equal(at(session, "Oil temperature", 10), 20); assert.equal(at(session, "Odometer", 10), null);
});
test("fuel used does not count gaps in the recording", () => assert.equal((session.litres() * 1000).toFixed(1), "5.0"));
test("a line stops at the present moment", () => assert.equal(linePath(session, "Engine speed", 10, 14, 100, 50, [0, 5000], 11), ""));
test("recordings are named by date", () => assert.match(title("live-2026-01-02T030405.jsonl"), /2 January/));

test("every reading has a place, even one nobody has described", () => {
  const all = ["Engine speed", "Fuel level", "Something new"], placed = groups(all).flatMap(g => g.names);
  assert.deepEqual([...placed].sort(), [...all].sort());
  assert.equal(groups(all).at(-1).title, "More from this car");
});
test("a group with nothing in it is left out", () => assert.deepEqual(groups(["Fuel level"]).map(g => g.title), ["Fuel"]));
test("a petrol engine is not described as a diesel", () => {
  const petrol = car({ "Fuel type": "Petrol", "Throttle position": 14 }), diesel = car({ "Fuel type": "Diesel", "Throttle position": 14 });
  assert.doesNotMatch(explain("Throttle position", petrol)[1], /[Dd]iesel/); assert.match(explain("Throttle position", diesel)[1], /[Dd]iesel/);
});
test("suction in a petrol engine is not called a resting turbo", () => {
  const words = explain("Intake manifold pressure", car({ "Fuel type": "Petrol", "Intake manifold pressure": 35 }))[1];
  assert.doesNotMatch(words, /turbo/); assert.match(words, /[Ss]uction/);
});
test("the parts of a petrol engine are described as petrol", () => {
  const petrol = car({ "Fuel type": "Petrol" }), diesel = car({ "Fuel type": "Diesel" });
  assert.match(describe("cylinders", petrol), /spark/); assert.doesNotMatch(describe("cylinders", petrol), /no spark/); assert.match(describe("cylinders", diesel), /no spark plugs/); assert.doesNotMatch(describe("fuel", petrol), /diesel/);
});
test("a fuel trim far from zero needs attention", () => {
  const trim = v => explain("Long term fuel trim, bank 1", car({ "Long term fuel trim, bank 1": v }))[0];
  assert.equal(trim(3), ""); assert.equal(trim(18), "bad"); assert.equal(trim(-18), "bad");
});
test("a petrol engine has a longer rev counter", () => {
  assert.deepEqual(limits(car({ "Fuel type": "Petrol" })), { top: 7000, red: 6000 }); assert.deepEqual(limits(car({ "Fuel type": "Diesel" })), { top: 5000, red: 4500 });
  assert.deepEqual(limits(car(), 7800), { top: 9000, red: 7800 });
});

test("the co-driver is silent when all is well", () => assert.equal(note(car({ "Road speed": 60 }), []), null));
test("the co-driver tells you to stop only when you must", () => {
  assert.equal(note(car({ "Coolant temperature": 121 }), ["P0401"]).level, "stop"); assert.equal(note(car(), ["P0401"]).level, "warn");
  assert.equal(note(car({ "Oil temperature": 40, "Engine speed": 3200 }), []).level, "tip");
});
test("the co-driver does not say all is well when readings are missing", () => assert.equal(note(() => null, []).level, "wait"));
test("the rev colour goes from blue through amber to red at the limit", () => {
  const rgb = f => revColor(f).match(/\d+/g).map(Number), [idle, mid, limit] = [rgb(.18), rgb(.62), rgb(1)];
  assert.ok(idle[2] > idle[0]); assert.ok(mid[0] > mid[1] && mid[1] > mid[2]); assert.ok(limit[0] > 230 && limit[1] < 60);
  assert.deepEqual(rgb(1.3), limit); assert.deepEqual(rgb(-1), rgb(0)); assert.notDeepEqual(rgb(.3), rgb(.4));
});
test("shift lamps come on towards the limit and flash at it", () => {
  assert.deepEqual(lamps(1000, 4500), { lit: 0, flash: false }); assert.equal(lamps(4000, 4500).lit > 0.4, true); assert.deepEqual(lamps(4600, 4500), { lit: 1, flash: true }); assert.deepEqual(lamps(null, 4500), { lit: 0, flash: false });
});
test("a trip adds up distance and fuel, and never across a gap", () => {
  const t = new Trip(); for (let s = 0; s <= 3600; s += 5) t.add(s, 60, 3);
  assert.equal(Math.round(t.km), 60); assert.equal(Math.round(t.litres * 10) / 10, 3); assert.equal(Math.round(t.per100 * 10) / 10, 5);
  t.add(9000, 60, 3); assert.equal(Math.round(t.km), 60);
});
test("a trip with no distance has no fuel economy", () => { const t = new Trip(); t.add(0, 0, 1); t.add(5, 0, 1); assert.equal(t.per100, null); });
test("a trip in a car that does not share its fuel use says so", () => { const t = new Trip(); t.add(0, 60, null); t.add(5, 60, null); assert.equal(t.litres, null); assert.equal(t.per100, null); });

test("a common fault code is explained, with where to look first", () => { assert.match(meaning("P0171").what, /Too much air/); assert.match(meaning("P0171").first, /air leak/); });
test("a code nobody has described gets no guess", () => { assert.equal(meaning("P1234"), null); assert.equal(meaning("C1162"), null); assert.equal(makersOwn("C1162"), true); assert.equal(makersOwn("P0171"), false); });
test("the verdict on one known fault says what it is", () => assert.match(says({}, ["P0171"])[2], /Too much air/));

const checked = { summary: "", freeze_frame: null, readiness: [], missing: [],
  standard: { faults: { stored: ["P0171"], pending: ["P0420"], permanent: null } },
  computers: [
    { address: { request: "7E0" }, role: "Engine", identity: { "Part number": "SIM-1" }, readings: [], faults: [{ code: "P0171", state: "now", warning_light: true }] },
    { address: { request: "7B0" }, role: "", identity: {}, readings: [], faults: null },
    { address: { request: "710" }, role: "", identity: {}, readings: [], faults: [] }],
  options: [{ title: "A", group: "ready", why: "Works." }, { title: "B", group: "not here", why: "Comes in a later version." }, { title: "C", group: "not here", why: "None answered." }],
  phases: { idle: [{ name: "Engine speed", value: 750, unit: "rpm" }, { name: "Fuel type", value: "Petrol", unit: "" }], fast: [{ name: "Engine speed", value: 2500, unit: "rpm" }] } };
test("a fault is listed once, and one no computer owned is not lost", () => assert.deepEqual(faults(checked).map(f => [f.code, f.state]), [["P0171", "Present now"], ["P0420", "Seen once, not confirmed"]]));
test("a silent computer is not shown as having no faults", () => assert.deepEqual(computers(checked).map(c => [c.name, c.faults, c.mood]), [["Engine", "1 fault", "bad"], ["Computer 7B0", "Did not say", ""], ["Computer 710", "No faults", "good"]]));
test("what is planned is kept apart from what is missing", () => { const o = options(checked); assert.deepEqual([o.ready.length, o.missing.map(x => x.title), o.later], [1, ["C"], ["B"]]); });
test("idle and 2,500 rpm are compared for numbers only", () => assert.deepEqual(phases(checked), [{ name: "Engine speed", unit: "rpm", idle: 750, fast: 2500 }]));
