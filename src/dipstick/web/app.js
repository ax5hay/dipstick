/* The page: one display with four screens, set in a cockpit or on its own, and the co-driver. */
import { CheckupView } from "./checkup.js";
import { CoDriver } from "./codriver.js";
import { revColor } from "./drive.js";
import { advance, ask, current, label, listen, live, number, open, page, past, play, red, says, seek, stale, text, unit } from "./data.js";
import { $, button, keep, load, make, put } from "./dom.js";
import { fmt } from "./meaning.js";
import { Overview, tint } from "./overview.js";
import { Readings } from "./readings.js";
import { duration, title } from "./session.js";
import { Trends } from "./trends.js";

const MODES = { cockpit: "Cockpit", simple: "Simple", codriver: "Co-driver" }, SPEEDS = [1, 4, 16];
const DIALS = [["Oil temperature", 150], ["Coolant temperature", 130], ["Engine speed", null], ["boost", 2], ["Fuel rate", 20]];
const checkup = new CheckupView(), screens = [new Overview(() => go(3)), new Readings(), new Trends(), checkup];
let screen = 0, mode = null, wanted = load("mode", "cockpit"), cockpit = null, scale = "";

/* ---------- the display ---------- */
const tabs = screens.map((s, i) => button("", s.title, () => go(i))); $("tabs").append(...tabs); $("screen").append(...screens.map(s => s.el));
function go(i) { screen = i; screens.forEach((s, n) => { s.el.hidden = n !== i; }); tabs.forEach((b, n) => { if (n === i) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); }); screens[i].resize?.(); refresh(); }

const instruments = DIALS.map(([name, top]) => { const v = make("output"), u = make("small"), i = make("i"), p = make("p"), el = make("div", name === "Engine speed" ? "tile rev" : "tile", make("h3", "", label(name)), make("div", "figure", v, u), make("div", "bar", i), p); $("instruments").append(el); return { name, top, v, u, i, p, el }; });
function tiles() { for (const { name, top, v, u, i, p, el } of instruments) { const n = number(name, current); el.hidden = number(name) === null; put(v, n === null ? "–" : name === "Engine speed" ? fmt(Math.round(n / 10) * 10) : text(name)); put(u, unit(name)); put(p, stale() ? "" : says(name)[1]); i.style.transform = `scaleX(${Math.max(0, Math.min(1, (n ?? 0) / (top ?? red().top)))})`; i.style.background = name === "Engine speed" ? revColor((n ?? 0) / red().red) : tint(name); } }

/* A row of lights that follows the engine speed all the way up to its limit. */
const SHIFT = 32, lights = Array.from({ length: SHIFT }, (_, i) => { const l = make("i"); l.style.setProperty("--c", revColor((i + 1) / SHIFT)); return l; }); $("shift").append(...lights);
function shift() { const n = current("Engine speed"), f = (n ?? 0) / red().red; lights.forEach((l, i) => l.classList.toggle("on", f * SHIFT > i + .5)); $("shift").classList.toggle("flash", f >= 1); }

/* ---------- where the display is ---------- */
const codriver = new CoDriver(() => dress(wanted)); document.body.append(codriver.el);
const views = Object.entries(MODES).map(([id, name]) => button("", name, () => { if (id !== "codriver") keep("mode", wanted = id); dress(id); })); $("modes").append(...views);
const roomy = () => innerWidth >= 1180 && innerHeight >= 680;
function dress(next) {
  if (next === "cockpit" && !roomy()) next = "simple";
  if (next !== mode) {
    if (mode === "codriver") codriver.close(); if (next !== "cockpit" && cockpit) { cockpit.dispose(); cockpit = null; $("cockpit").replaceChildren(); } mode = next; document.body.dataset.mode = mode;
    if (mode === "cockpit") mount();
    if (mode === "codriver") codriver.open(); views.forEach((b, i) => b.setAttribute("aria-pressed", Object.keys(MODES)[i] === mode)); $("light").hidden = mode !== "simple"; look();
  }
  fit();
}
/* Loaded only when wanted. If it cannot be, or this computer cannot draw it, everything still works without it. */
async function mount() {
  try { const { Cockpit } = await import("./cockpit/cockpit.js"); if (mode !== "cockpit" || cockpit) return; const canvas = make("canvas"); $("cockpit").replaceChildren(canvas); cockpit = new Cockpit(canvas); scale = ""; fit(); cockpit.sweep(); }
  catch (error) { console.warn("The cockpit cannot be shown here.", error); $("cockpit").replaceChildren(); cockpit = null; wanted = "simple"; dress("simple"); }
}
function fit() {
  const d = $("display").style; if (cockpit) { cockpit.resize(); const s = cockpit.screen(); d.cssText = `left:${s.x}px;top:${s.y}px;width:${s.width}px;height:${s.height}px;border-radius:${s.radius}px;--lx:${innerWidth / 2 - s.x + s.unit}px;--lw:${2.94 * s.unit}px;--ly:${innerHeight / 2 - s.y - $("screen").offsetTop}px`; } else d.cssText = "";
  views[0].disabled = !roomy(); views[0].title = roomy() ? "" : "Needs a larger window"; screens[screen].resize?.(); refresh();
}
function look() { document.documentElement.dataset.theme = mode === "simple" && load("light", false) ? "light" : "dark"; put($("light"), load("light", false) ? "Dark" : "Light"); screens[0].engine.theme(document.documentElement.dataset.theme === "light" ? "studio" : "race"); }
$("light").addEventListener("click", () => { keep("light", !load("light", false)); look(); });
addEventListener("resize", () => dress(mode === "codriver" ? mode : wanted));

/* ---------- live and recordings ---------- */
const menu = on => { $("sources").hidden = !on; $("source").setAttribute("aria-expanded", on); if (on) $("sources").querySelector("button")?.focus(); };
$("source").addEventListener("click", () => menu($("sources").hidden)); addEventListener("pointerdown", e => { if (!e.target.closest(".source")) menu(false); }); addEventListener("keydown", e => { if (e.key === "Escape") menu(false); if (e.key === " " && page.source === "past" && !e.target.closest("button, input, select")) { e.preventDefault(); play(!past.playing); } });
async function list() {
  try { page.recordings = await ask("/recordings"); } catch { return; }
  const pick = (name, chosen, act) => { const b = button("", name, () => { menu(false); act(); }); b.setAttribute("aria-pressed", chosen); return b; };
  $("sources").replaceChildren(...(live.status === "off" ? [] : [pick(live.simulated ? "The simulated car, live" : "The car, live", page.source === "live", () => { page.source = "live"; list(); refresh(); })]), ...page.recordings.map(n => pick(title(n), page.source === "past" && n === past.name, () => watch(n)))); $("source").disabled = !$("sources").children.length;
}
async function watch(name) { try { await open(name); } catch { page.source = "live"; } await list(); refresh(); }
$("play").addEventListener("click", () => { play(!past.playing); refresh(); }); $("speed").addEventListener("click", () => { past.speed = SPEEDS[(SPEEDS.indexOf(past.speed) + 1) % 3]; put($("speed"), `${past.speed}×`); }); $("seek").addEventListener("input", e => { seek(e.target.value / 1000); refresh(); });
const clock = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function refresh() {
  if (mode === "codriver") { codriver.refresh(); return; }
  const recorded = page.source === "past" && past.series; put($("source"), recorded ? title(past.name) : live.status === "off" ? "No car" : live.simulated ? "Simulated car" : "Your car");
  const busy = checkup.busy; $("state").dataset.mood = recorded ? "" : live.status === "live" ? "good" : live.status === "off" ? "" : "bad"; put($("state"), recorded ? "Recording" : busy && screen !== 3 ? "Check-up running" : live.status === "live" ? "Live" : live.status === "off" ? "" : live.status === "lost" ? "Stopped" : "Connecting"); tabs[3].classList.toggle("busy", Boolean(busy));
  $("player").hidden = !recorded; if (recorded) { const all = duration(past.series), t = past.t - past.series.start; put($("clock"), clock(t)); put($("length"), clock(all)); $("seek").value = t / all * 1000; $("seek").setAttribute("aria-valuetext", clock(t)); put($("play"), past.playing ? "Pause" : "Play"); }
  if (mode === "simple") tiles(); screens[screen].refresh();
}

let settled = false;
listen(async ({ checked }) => {
  if (checked) { await checkup.finished(); }
  if (!settled) { settled = true; await list(); if (live.status === "off" && page.recordings.length) await watch(page.recordings[0]); }
});

/* ---------- one clock for everything ---------- */
let last = performance.now(), due = 0;
function tick(t) {
  const dt = Math.min(.1, (t - last) / 1000); last = t; advance(dt); codriver.track();
  if (t > due) { due = t + 200; refresh(); }
  if (mode === "codriver") codriver.frame(dt); else { shift(); screens[screen].frame?.(dt); }
  if (cockpit) { const r = red(), k = `${r.top} ${r.red}`; if (k !== scale) { scale = k; cockpit.configure(r); } cockpit.set({ rpm: current("Engine speed"), boost: number("boost", current), fuel: current("Fuel rate"), coolant: current("Coolant temperature"), oil: current("Oil temperature") }); cockpit.frame(dt); }
  requestAnimationFrame(tick);
}
go(0); dress(location.hash === "#co-driver" ? "codriver" : wanted); requestAnimationFrame(tick);
window.dipstick = { page, live, past, go, dress, play, seek };
