/* Readings over time: from the live stream, or from a recording. No drawing here. */
export class Series {
  constructor() { this.t = {}; this.v = {}; this.unit = {}; this.start = Infinity; this.end = -Infinity; this.top = 1; }
  add(t, name, value, unit) {
    (this.t[name] ??= []).push(t); (this.v[name] ??= []).push(value); this.unit[name] = unit;
    this.start = Math.min(this.start, t); this.end = Math.max(this.end, t); if (name === "Engine speed") this.top = Math.max(this.top, value);
  }
  first(name) { return this.v[name]?.[0] ?? null; }
  last(name) { return this.t[name] ? [this.t[name].at(-1), this.v[name].at(-1)] : null; }
  /* Fuel used up to a moment. A gap in the readings counts as nothing, not as a guess. */
  litres(until = Infinity) {
    const t = this.t["Fuel rate"] ?? [], v = this.v["Fuel rate"] ?? []; let sum = 0;
    for (let i = 1; i < t.length && t[i] <= until; i++) if (t[i] - t[i - 1] < 10) sum += (v[i] + v[i - 1]) / 2 * (t[i] - t[i - 1]) / 3600;
    return sum;
  }
}

/* The value at a moment: the newest reading not after it. Before the first reading, the first one, because the
   car had that temperature all along; it had just not been asked yet. */
export function at(series, name, time) {
  const t = series.t[name]; if (!t) return null; let lo = 0, hi = t.length - 1;
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (t[mid] <= time) lo = mid; else hi = mid - 1; }
  return series.v[name][lo];
}

export const duration = s => Math.max(1, s.end - s.start);

/* One JSON row a line. A line cut off when the laptop lost power is skipped. */
export function parse(text) {
  const s = new Series();
  for (const line of text.split("\n")) { if (!line) continue; let row; try { row = JSON.parse(line); } catch { continue; } if (Array.isArray(row) && row.length === 4 && typeof row[0] === "number") s.add(...row); }
  return s;
}

export function title(name) {
  const m = name.match(/(\d{4})-(\d\d)-(\d\d)T(\d\d)(\d\d)/); if (!m) return name;
  return new Date(+m[1], m[2] - 1, +m[3], +m[4], +m[5]).toLocaleString("en-IN", { weekday: "short", day: "numeric", month: "long", hour: "numeric", minute: "2-digit" });
}

/* An SVG path of one reading between two times, drawn as far as `to`. */
export function linePath(s, name, a, b, w, h, range, to = b) {
  const t = s.t[name], v = s.v[name]; if (!t || t.length < 2) return ""; let [lo, hi] = range ?? [Math.min(...v), Math.max(...v)]; if (hi - lo < 1e-6) { lo -= 1; hi += 1; }
  const every = Math.max(1, Math.floor(t.length / w)), out = []; for (let i = 0; i < t.length; i += every) if (t[i] >= a && t[i] <= to) out.push(`${((t[i] - a) / (b - a) * w).toFixed(1)},${(h - (v[i] - lo) / (hi - lo) * h).toFixed(1)}`);
  return out.length > 1 ? "M" + out.join("L") : "";
}
