/* Every reading the car gives, with what it means. */
import { get, label, names, says, stale, text, unit } from "./data.js";
import { button, make, put } from "./dom.js";
import { READINGS, groups } from "./meaning.js";

const part = (v, [a, b]) => `${Math.max(0, Math.min(100, (v - a) / (b - a) * 100))}%`;
export class Readings {
  title = "Readings";
  constructor() {
    this.key = ""; this.rows = []; this.index = make("nav", "index"); this.index.setAttribute("aria-label", "Groups of readings"); this.body = make("div", "scroll"); this.body.tabIndex = 0; this.body.setAttribute("aria-label", "All readings");
    this.el = make("div", "view readings", this.index, this.body);
  }
  lay(all) {
    this.rows = []; const at = this.body.scrollTop, found = groups(all);
    this.body.replaceChildren(...found.map(g => {
      const grid = make("div", "grid"), set = make("section", "", make("h2", "", g.title), make("p", "", g.about), grid);
      for (const name of g.names) {
        const s = READINGS[name] ?? {}, v = make("output"), u = make("small"), w = make("p"), bar = make("i", "bar"), dot = make("b"); let row;
        if (s.r) { if (s.ok) { const ok = make("u"); ok.style.left = part(s.ok[0], s.r); ok.style.right = `calc(100% - ${part(s.ok[1], s.r)})`; bar.append(ok); } bar.append(dot); }
        grid.append(row = make("div", "reading", make("h3", "", label(name)), make("div", "figure", v, u), s.r ? bar : null, w)); this.rows.push({ name, s, v, u, w, dot, row });
      }
      return set;
    }));
    this.index.replaceChildren(...found.map((g, i) => button("", `${g.title} ${g.names.length}`, () => { const s = this.body.children[i]; this.body.scrollTo({ top: s.offsetTop - this.body.offsetTop, behavior: "smooth" }); })));
    this.body.scrollTop = at;
  }
  refresh() {
    const all = names(), key = [...all].sort().join(); if (key !== this.key) { this.key = key; this.lay(all); }
    this.body.classList.toggle("stale", stale());
    for (const { name, s, v, u, w, dot, row } of this.rows) { const value = get(name), [mood, words] = says(name); put(v, text(name)); put(u, unit(name)); put(w, words); row.dataset.mood = mood; if (s.r && value !== null) dot.style.left = part(value * (s.k ?? 1), s.r); }
  }
}
