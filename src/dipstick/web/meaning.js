import { meaning } from "./codes.js";

/* What the numbers mean, in words. No drawing here, so it can be tested on its own.
   `get(name)` returns a reading's value now, or null. */
export const fmt = (v, d = 0) => v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });

export function derive(get) {
  const map = get("Intake manifold pressure"), out = get("Barometric pressure");
  return {
    running: (get("Engine speed") ?? 0) > 300,
    petrol: /Petrol|Ethanol|Methanol|gas/i.test(get("Fuel type") ?? ""),
    boost: map === null || out === null ? null : Math.max(0, (map - out) / 100),
    exhaust: get("Exhaust temperature 1"),
    filter: get("Particulate filter temperature 1") ?? get("Exhaust temperature 2"),
    coldest: Math.min(get("Coolant temperature") ?? Infinity, get("Oil temperature") ?? Infinity),
  };
}

/* r: the span of the gauge. ok: the usual part of it. d: decimals. k: scale. say(value, get, derived) returns words,
   or ["bad", words] when something needs attention. */
export const READINGS = {
  "Engine speed": { r: [0, 5000], unit: "rpm", say: (v, g, x) => v < 300 ? "Not turning." : v > 3000 && x.coldest < 70 ? "High for an engine this cold. Let the oil warm first." : v > 3800 ? "Near the top of its range." : v > 1400 ? "Where a turbo diesel pulls best." : x.coldest < 60 ? "Idling a touch fast to warm itself." : "A calm, settled idle." },
  "Engine load": { r: [0, 100], say: (v, g, x) => !x.running ? "Nothing to do while it is off." : v < 60 ? "Working lightly for this speed." : v < 88 ? "Working properly." : "Giving nearly all it has at this speed." },
  "Torque delivered": { r: [0, 100], say: (v, g) => g("Reference torque") === null ? "Share of the engine's reference twist." : `About ${fmt(Math.max(0, v) * g("Reference torque") / 100)} Nm of twist. At idle, most of it just keeps the engine turning.` },
  "Road speed": { r: [0, 200], say: v => v < 1 ? "Standing still." : "As the engine computer sees it. The dial usually shows a little more." },
  "Check engine light": { say: v => v === "off" ? "Nothing to complain about." : ["bad", "The car has found a fault. Have it read."] },
  "Intake manifold pressure": { label: "Air pressure, inside", r: [20, 260], say: (v, g, x) => v < (g("Barometric pressure") ?? 100) - 12 ? "Suction. Normal while the air flap is nearly shut." : x.boost === null ? "Compared with the air outside, this gives boost." : x.boost < .08 ? "The same as outside, so the turbo is resting." : `The turbo is adding ${fmt(x.boost, 2)} bar.` },
  "Barometric pressure": { label: "Air pressure, outside", r: [60, 110], say: v => v > 95 ? "Close to sea level. Plenty of air." : "Thinner air, so a little less power." },
  "Outside air temperature": { label: "Outside air", r: [-10, 50], say: v => v < 24 ? "Cool, dense air. Engines like it." : "Warm air is thinner, so the turbo works a little harder." },
  "Intake air temperature": { label: "Air reaching the engine", r: [-10, 90], ok: [0, 60], say: v => v < 60 ? "Nice and cool." : "Warm. Usual in slow traffic." },
  "EGR commanded": { label: "Exhaust fed back in", r: [0, 100], say: v => v < 1 ? "Closed for now." : "A little exhaust goes back in, to burn cooler and make less NOx." },
  "EGR error": { label: "How well that valve obeys", r: [-60, 60], ok: [-15, 15], say: v => Math.abs(v) <= 15 ? "Where it was told to be." : "Off target. Normal for a moment when the engine speeds up." },
  "Throttle position": { label: "Air flap", r: [0, 100], say: (v, g, x) => x.petrol ? v < 25 ? "Nearly shut, as it should be with your foot off." : "Open, letting air in." : "Diesels keep this mostly open. It is not your pedal." },
  "Fuel rail pressure": { label: "Injection pressure", r: [0, 2000], k: .01, unit: "bar", say: v => v < 5000 ? "No pressure while the engine is off." : `About ${fmt(v / 230)} times the pressure in a car tyre.` },
  "Fuel rate": { label: "Fuel burning", r: [0, 25], d: 2, say: (v, g, x) => { const s = g("Road speed"); return !x.running ? "Nothing is burning." : v === 0 ? "Fuel is cut while the engine slows down." : s > 5 ? `Right now, ${fmt(s / v, 1)} km from each litre.` : `An hour like this would use ${fmt(v, 1)} litres.`; } },
  "Injection timing": { r: [-20, 30], d: 1, say: v => `Fuel goes in ${fmt(Math.abs(v), 1)}° ${v >= 0 ? "before" : "after"} the piston reaches the top.` },
  "Relative accelerator pedal": { label: "Your right foot", r: [0, 100], say: v => v < 1 ? "Off the pedal." : v < 40 ? "Gentle." : "Asking for power." },
  "Coolant temperature": { label: "Coolant", r: [0, 130], ok: [78, 105], say: v => v < 45 ? "Cold. It needs a few minutes yet." : v < 78 ? "Warming up." : v < 106 ? "Exactly where it should be." : v < 118 ? ["bad", "Hotter than usual. Ease off and watch it."] : ["bad", "Too hot. Stop safely and switch off."] },
  "Oil temperature": { label: "Oil", r: [0, 150], ok: [75, 120], say: v => v < 50 ? "Still thick. Turbo and bearings are best protected once it is warm." : v < 75 ? "Thinning out. Nearly ready for normal driving." : v < 122 ? "Warm and flowing." : ["bad", "Very hot. Ease off."] },
  "Control module voltage": { label: "Battery and alternator", r: [10, 16], d: 1, ok: [13.2, 15.1], say: (v, g, x) => x.running ? v < 13 ? ["bad", "The alternator does not seem to be charging."] : v <= 15.1 ? "The alternator is charging the battery." : "Charging higher than usual." : v >= 12.2 ? "Healthy enough with the engine off." : "Low. It may struggle to start the car." },
  "Exhaust temperature 1": { label: "Exhaust, first sensor", r: [0, 850], ok: [100, 700], say: v => v < 60 ? "Barely warm." : v < 180 ? "Cool. Normal at idle or under a light load." : v < 700 ? "Normal working heat." : "Very hot. Idle a minute before switching off." },
  "Exhaust temperature 2": { label: "Exhaust, second sensor", r: [0, 850], ok: [100, 700], say: (v, g) => v > (g("Exhaust temperature 1") ?? v) ? "Warmer than the first, because it is still holding heat." : "Cooler, further down the pipe." },
  "Particulate filter temperature 1": { label: "Soot filter, going in", r: [0, 750], say: v => v > 500 ? "Hot enough to burn off soot. Try not to switch off now." : "Collecting soot. It burns clean above roughly 550°, usually on a longer drive." },
  "Particulate filter temperature 2": { label: "Soot filter, coming out", r: [0, 750], say: (v, g) => { const a = g("Particulate filter temperature 1"); return a !== null && a > v + 5 ? `${fmt(a - v)}° cooler than going in. The filter is still soaking up heat.` : "Heated right through."; } },
  "Distance since faults cleared": { say: () => "Since someone last cleared its fault memory. The car has covered at least this much." },
  "Time since faults cleared": { label: "Running time since then", show: v => v > 180 ? fmt(v / 60) : fmt(v), units: v => v > 180 ? "hours" : "minutes", say: (v, g) => g("Distance since faults cleared") && v ? `An average of ${fmt(g("Distance since faults cleared") / (v / 60))} km/h over all that time.` : "Counted while the engine runs." },
  "Warm-ups since faults cleared": { say: v => v >= 255 ? "255 is as high as this counter goes." : "Full warm-ups, from cold to hot." },
  "Distance with check engine light on": { label: "Driven with the warning light on", say: v => v === 0 ? "None. Nobody has been ignoring a warning." : ["bad", "Have the fault read."] },
  "Fuel type": { say: () => "What the engine computer believes it burns." },
  "OBD standard": { say: () => "The rule book its diagnostics follow." },
  "Reference torque": { say: () => "The 100% mark for the torque reading, not the advertised figure." },
  "Fuel level": { label: "Fuel in the tank", r: [0, 100], say: v => v < 12 ? "Low. Time to fill up." : "The gauge in the car may be set to read a little lower." },
  "Air flow": { label: "Air flowing in", r: [0, 200], d: 1, say: (v, g, x) => !x.running ? "Still air." : "How much air the engine breathes each second." },
  "Ignition timing advance": { label: "Spark timing", r: [-20, 50], d: 1, say: v => `The spark comes ${fmt(Math.abs(v), 1)}° ${v >= 0 ? "before" : "after"} the piston reaches the top.` },
  "Absolute load": { label: "Filling of the cylinders", r: [0, 200], say: () => "Air drawn in, compared with a full cylinder. A turbo can pass 100%." },
  "Fuel pressure": { label: "Fuel pump pressure", say: () => "What the pump in the tank delivers." },
  "Fuel rail pressure, relative": { label: "Injection pressure", k: .01, unit: "bar", say: () => "Fuel pressure compared with the air in the engine." },
  "Fuel rail pressure, absolute": { label: "Injection pressure", k: .01, unit: "bar", say: () => "What the injectors have to work with." },
  "Air-fuel ratio commanded": { label: "Mixture asked for", d: 2, r: [.5, 1.5], say: v => Math.abs(v - 1) < .03 ? "The ideal mix, where the exhaust cleans best." : v < 1 ? "Rich: extra fuel, for power or to warm up." : "Lean: extra air." },
  "Ethanol in fuel": { r: [0, 100], say: () => "What the car believes is mixed into the petrol." },
  "Evaporative purge commanded": { label: "Tank fumes burnt", r: [0, 100], say: v => v < 1 ? "Not now." : "Fumes from the tank are being burnt instead of let out." },
  "Relative throttle position": { label: "Air flap, from its rest", r: [0, 100], say: () => "The same flap, counted from where it rests." },
  "Throttle commanded": { label: "Air flap, asked for", r: [0, 100], say: (v, g) => g("Throttle position") === null ? "Where the computer wants it." : "Compare it with where the flap is." },
  "Torque asked for": { r: [0, 100], say: (v, g) => g("Torque delivered") === null ? "What you and the car ask of the engine." : "Compare it with what is delivered." },
  "Hybrid battery charge": { r: [0, 100], say: v => v < 20 ? "Low. The engine will charge it." : "Ready to help." },
  "Odometer": { say: () => "As the engine computer counts it." },
  "Time since engine start": { label: "Running for", show: v => v >= 60 ? fmt(v / 60) : fmt(v), units: v => v >= 60 ? "minutes" : "seconds", say: () => "Since this start." },
  "Stored fault count": { label: "Fault codes stored", say: v => v === 0 ? "None." : ["bad", "The check-up shows which."] },
  "Time with check engine light on": { label: "Time with the warning light on", say: v => v === 0 ? "None." : ["bad", "Have the fault read."] },
  "Accelerator pedal D": { label: "Pedal sensor, first", d: 1, r: [0, 100], say: () => "At rest it does not read zero." },
  "Accelerator pedal E": { label: "Pedal sensor, second", d: 1, r: [0, 100], say: () => "Reads about half the first, so a broken one is noticed." },
};

const trim = say => ({ r: [-30, 30], d: 1, ok: [-10, 10], say: v => Math.abs(v) <= 10 ? say : ["bad", v > 0 ? "Adding a lot of fuel. Often an air leak, or too little fuel arriving." : "Taking away a lot of fuel. Often a leaking injector, or too much pressure."] });
for (const bank of [1, 2]) {
  READINGS[`Short term fuel trim, bank ${bank}`] = { label: `Fuel correction now, bank ${bank}`, r: [-30, 30], d: 1, ok: [-10, 10], say: () => "It moves all the time as the car fine-tunes the mixture." };
  READINGS[`Long term fuel trim, bank ${bank}`] = { label: `Fuel correction learnt, bank ${bank}`, ...trim("A small correction. The mixture is healthy.") };
  for (const sensor of [1, 2]) READINGS[`Catalyst temperature, bank ${bank} sensor ${sensor}`] = { label: `Catalyst, bank ${bank} sensor ${sensor}`, r: [0, 1000], ok: [250, 900], say: v => v < 250 ? "Too cool to clean the exhaust yet." : v < 900 ? "Hot enough to do its job." : ["bad", "Very hot. Ease off."] };
}

export const SETS = [
  ["Engine", "How hard it is working.", ["Engine speed", "Engine load", "Torque delivered", "Torque asked for", "Absolute load", "Road speed", "Time since engine start", "Check engine light", "Stored fault count"]],
  ["Air", "What the engine breathes.", ["Intake manifold pressure", "Barometric pressure", "Outside air temperature", "Intake air temperature", "Air flow", "EGR commanded", "EGR error", "Throttle position", "Throttle commanded", "Relative throttle position"]],
  ["Fuel", "Squeezed hard, then sprayed as a mist.", ["Fuel level", "Fuel rate", "Fuel rail pressure", "Fuel rail pressure, relative", "Fuel rail pressure, absolute", "Fuel pressure", "Injection timing", "Ignition timing advance", "Air-fuel ratio commanded", "Short term fuel trim, bank 1", "Long term fuel trim, bank 1", "Short term fuel trim, bank 2", "Long term fuel trim, bank 2", "Ethanol in fuel", "Evaporative purge commanded", "Relative accelerator pedal", "Accelerator pedal D", "Accelerator pedal E"]],
  ["Heat and power", "Warm is healthy. Hot is not.", ["Coolant temperature", "Oil temperature", "Control module voltage", "Hybrid battery charge"]],
  ["Exhaust", "It spins the turbo, then a filter catches the soot.", ["Exhaust temperature 1", "Exhaust temperature 2", "Particulate filter temperature 1", "Particulate filter temperature 2", "Catalyst temperature, bank 1 sensor 1", "Catalyst temperature, bank 1 sensor 2", "Catalyst temperature, bank 2 sensor 1", "Catalyst temperature, bank 2 sensor 2"]],
  ["The long view", "What it remembers between services.", ["Distance since faults cleared", "Time since faults cleared", "Warm-ups since faults cleared", "Distance with check engine light on", "Time with check engine light on", "Odometer", "Fuel type", "OBD standard", "Reference torque"]],
];

/* Every reading the car gave, in groups. One that is not described here still gets a place. */
export function groups(names) {
  const known = new Set(SETS.flatMap(([, , list]) => list)), out = SETS.map(([title, about, list]) => ({ title, about, names: list.filter(n => names.includes(n)) }));
  out.push({ title: "More from this car", about: "Read correctly, but not explained here yet.", names: names.filter(n => !known.has(n)) });
  return out.filter(g => g.names.length);
}

/* The span of the rev counter and where its red part starts. Typical for the fuel, unless the person set their own limit. */
export function limits(get, own = null) {
  if (own) return { top: Math.ceil((own + 700) / 1000) * 1000, red: own };
  return derive(get).petrol ? { top: 7000, red: 6000 } : { top: 5000, red: 4500 };
}

/* lead: the reading shown large. Others are listed under it. */
export const PARTS = {
  turbo: { title: "Turbo", about: "Exhaust spins a wheel at the back. It shares a shaft with this one, which pulls in fresh air and packs it into the engine.", lead: "boost", rest: ["Intake manifold pressure", "Barometric pressure", "Intake air temperature"] },
  cylinders: { title: "Cylinders", about: "Four pistons fire in the order 1, 3, 4, 2. Air is squeezed until it is hot enough to light the fuel by itself, so there are no spark plugs.", lead: "Engine speed", rest: ["Engine load", "Torque delivered", "Relative accelerator pedal"] },
  fuel: { title: "Fuel", about: "One rail holds diesel at enormous pressure and feeds all four injectors. Each opens for about a thousandth of a second.", lead: "Fuel rail pressure", rest: ["Fuel rate", "Injection timing"] },
  coolant: { title: "Coolant", about: "It runs through channels around the cylinders and carries away heat. The coloured strips are those channels.", lead: "Coolant temperature", rest: ["Outside air temperature", "Oil temperature"] },
  oil: { title: "Oil", about: "It waits in the sump, then is pumped to every bearing and to the turbo. Cold oil is thick and arrives slowly.", lead: "Oil temperature", rest: ["Coolant temperature", "Engine speed"] },
  exhaust: { title: "Exhaust", about: "Burnt gas leaves here and drives the turbo on its way out. The pipes change colour as they heat.", lead: "Exhaust temperature 1", rest: ["Exhaust temperature 2", "EGR commanded", "EGR error"] },
  filter: { title: "Soot filter", about: "A block of tiny channels that traps soot. On a longer drive it gets hot enough to burn itself clean.", lead: "Particulate filter temperature 1", rest: ["Particulate filter temperature 2"] },
  charging: { title: "Alternator", about: "A belt from the engine turns it. It runs everything electrical and refills the battery.", lead: "Control module voltage", rest: ["Engine speed"] },
};

/* What a part does. Two of them work differently in a petrol engine. */
const PETROL = { cylinders: "Pistons fire one after another. A spark plug lights a mix of petrol and air in each.", fuel: "A pump sends petrol to the injectors, which spray it as a fine mist." };
export const describe = (part, get) => derive(get).petrol && PETROL[part] || PARTS[part].about;

export function explain(name, get) {
  const spec = READINGS[name], v = get(name); if (!spec || v === null) return ["", ""];
  const said = spec.say(v, get, derive(get)); return Array.isArray(said) ? said : ["", said];
}
export function show(name, v) {
  const s = READINGS[name] ?? {}; if (v === null) return "–"; if (s.show) return s.show(v); return typeof v === "number" ? fmt(v * (s.k ?? 1), s.d ?? 0) : v;
}

/* The one thing worth knowing now. */
export function verdict(get, codes) {
  const c = get("Coolant temperature"), o = get("Oil temperature"), v = get("Control module voltage"), x = derive(get);
  if (c === null) return ["", "Reading the car", "Everything arrives within a few seconds."];
  if (c >= 118) return ["bad", "Too hot. Stop somewhere safe.", `Coolant is at ${fmt(c)}°. Switch off, and do not open the cap while it is hot.`];
  if (codes.length) return ["bad", codes.length === 1 ? "The car reports a fault" : `The car reports ${codes.length} faults`, codes.length === 1 && meaning(codes[0]) ? `${meaning(codes[0]).what} (${codes[0]}). Look first at: ${meaning(codes[0]).first.replace(/^./, c => c.toLowerCase())}.` : `${codes.join(", ")}. Have ${codes.length === 1 ? "it" : "them"} looked at.`];
  if (!x.running) return ["", "The engine is resting", "It comes alive when you start it."];
  if (v !== null && v < 13) return ["bad", "The battery is not charging", `Only ${fmt(v, 1)} volts with the engine running. Have the alternator checked.`];
  if ((get("Engine speed") > 3000 || x.boost > .5) && x.coldest < 70) return ["", "Easy, it is still cold", `${o === null ? "Coolant" : "Oil"} is at ${fmt(o ?? c)}°. Save the hard work until it passes 75°.`];
  if (x.boost > .5) return ["", "Pulling hard", `The turbo is packing in ${fmt(x.boost, 2)} bar of extra air.`];
  if (x.filter > 500) return ["", "The soot filter is hot enough to clean itself", "If you can, keep going until it cools."];
  if (x.coldest < 40) return ["", "Still cold, and that is fine", "Driving off gently warms it faster than idling, and is easier on it."];
  if (x.coldest < 60) return ["", "Waking up nicely", "Ready for gentle driving. Save the hard acceleration for later."];
  if (x.coldest < 75) return ["", "Nearly warm", "Normal driving is fine now."];
  return ["", "Warm and ready", "Everything is where it should be."];
}
