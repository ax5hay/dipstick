/* Up to four readings over time, each on its own scale, with one shared moment. */
import { get, label, names, now, page, past, seek, series, span, stale, text, unit } from "./data.js";
import { button, keep, load, make, put, svg } from "./dom.js";
import { READINGS, fmt } from "./meaning.js";
import { at, linePath } from "./session.js";

const MOST = 4, SPANS = [["Last 2 min", 120], ["Last 10 min", 600], ["All", Infinity]];
export class Trends {
  title = "Trends";
  constructor() {
    this.chosen = load("trends", ["Coolant temperature", "Oil temperature", "Engine speed", "Intake manifold pressure"]); this.length = Infinity; this.hover = null; this.key = "";
    this.list = make("div", "scroll pick"); this.charts = make("div", "charts"); this.note = make("p", "hint");
    this.spans = make("div", "seg", ...SPANS.map(([t, s]) => button("", t, () => { this.length = s; this.refresh(); })));
    this.el = make("div", "view trends", make("div", "side", make("h2", "", "Compare over time"), this.note, this.list), make("div", "plot", this.spans, this.charts));
    this.charts.addEventListener("pointermove", e => { const r = this.charts.getBoundingClientRect(); this.hover = Math.max(0, Math.min(1, (e.clientX - r.left - this.left) / (r.width - this.left))); this.refresh(); });
    this.charts.addEventListener("pointerleave", () => { this.hover = null; this.refresh(); });
    this.charts.addEventListener("click", () => { if (page.source === "past" && this.hover !== null) { const [a, b] = this.window(); seek((a + this.hover * (b - a) - past.series.start) / (past.series.end - past.series.start)); this.refresh(); } });
    this.left = 150;
  }
  window() { const [a, b] = span(), end = page.source === "past" && this.length < Infinity ? Math.min(b, Math.max(past.t + this.length / 2, a + this.length)) : b; return [Math.max(a, end - this.length), end]; }
  lay(all) {
    this.list.replaceChildren(...all.map(n => { const b = button("", label(n), () => { this.chosen = this.chosen.includes(n) ? this.chosen.filter(x => x !== n) : [...this.chosen, n].slice(-MOST); keep("trends", this.chosen); this.refresh(); }); b.dataset.name = n; return b; }));
  }
  refresh() {
    const all = names().filter(n => typeof get(n) === "number").sort((a, b) => label(a).localeCompare(label(b))), key = all.join(); if (key !== this.key) { this.key = key; this.lay(all); }
    const shown = this.chosen.filter(n => all.includes(n)); for (const b of this.list.children) b.setAttribute("aria-pressed", shown.includes(b.dataset.name));
    [...this.spans.children].forEach((b, i) => b.setAttribute("aria-pressed", SPANS[i][1] === this.length));
    put(this.note, page.source === "past" ? `Choose up to ${MOST}. Click a chart to go to that moment.` : `Choose up to ${MOST}. Point at a chart to read a moment.`);
    if (!span() || !shown.length) { this.charts.replaceChildren(make("p", "empty", span() ? "Choose a reading on the left." : "Nothing to draw yet. Readings appear here as the car sends them.")); return; }
    const [a, b] = this.window(), s = series(), w = this.charts.clientWidth, h = Math.floor((this.charts.clientHeight - 24) / shown.length), left = this.left = w < 700 ? 104 : 150, W = w - left; if (W < 40 || h < 20) return;
    const time = this.hover !== null ? a + this.hover * (b - a) : Math.min(now(), s.end), x = left + (time - a) / (b - a) * W, out = svg("svg", { viewBox: `0 0 ${w} ${h * shown.length + 24}`, role: "img", "aria-label": `${shown.map(label).join(", ")} over time` });
    shown.forEach((n, i) => {
      const y = i * h, k = READINGS[n]?.k ?? 1, d = READINGS[n]?.d ?? 0, inside = s.v[n].filter((_, j) => s.t[n][j] >= a && s.t[n][j] <= b); let lo = Math.min(...inside), hi = Math.max(...inside); if (!inside.length) lo = hi = get(n); if (hi - lo < 1e-6) { lo -= 1; hi += 1; }
      const pad = 12, g = svg("g", { transform: `translate(0 ${y})` }), plot = svg("g", { transform: `translate(${left} ${pad})` });
      g.append(svg("line", { class: "rule", x1: 0, x2: w, y1: h, y2: h }), svg("text", { class: "name", x: 0, y: 20 }, label(n)), svg("text", { class: "now", x: 0, y: Math.min(h - 10, 48) }, this.hover === null ? `${text(n)} ${unit(n)}` : `${fmt(at(s, n, time) * k, d)} ${unit(n)}`));
      if (h > 74) g.append(svg("text", { class: "range", x: 0, y: h - 12 }, `${fmt(lo * k, d)} to ${fmt(hi * k, d)}`));
      const draw = (to, cls) => { const p = svg("path", { class: cls, d: linePath(s, n, a, b, W, h - pad * 2, [lo, hi], to) }); p.dataset.n = i; plot.append(p); };
      if (page.source === "past") { draw(b, "rest"); draw(past.t, ""); } else draw(b, stale() ? "rest" : ""); g.append(plot); out.append(g);
    });
    out.append(svg("line", { class: "moment", x1: x, x2: x, y1: 0, y2: h * shown.length })); const total = b - a, step = [5, 10, 30, 60, 120, 300, 600, 1800, 3600].find(n => total / n <= 8) ?? 7200;
    for (let t = step; t < total - step * .3; t += step) out.append(svg("text", { class: "range", x: left + t / total * W, y: h * shown.length + 18, "text-anchor": "middle" }, t >= 60 ? `${fmt(t / 60, t % 60 ? 1 : 0)} min` : `${t} s`));
    this.charts.replaceChildren(out);
  }
}
