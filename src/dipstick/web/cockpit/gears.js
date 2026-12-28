/* Gear shapes, with involute teeth at a 20 degree pressure angle. Tooth 0 is centred on angle 0. */
import * as T from "../vendor/three.js";

export const TAU = Math.PI * 2;
const PRESSURE = 20 * Math.PI / 180, inv = a => Math.tan(a) - a, polar = (r, a) => [r * Math.cos(a), r * Math.sin(a)];

function flank(z, m, inner = false) {
  const r = m * z / 2, base = r * Math.cos(PRESSURE), low = r - (inner ? 0.94 : 1.2) * m, high = r + (inner ? 1.2 : 0.94) * m;
  const half = Math.PI / (2 * z) * (inner ? 1.05 : 0.95) + inv(PRESSURE), width = p => half - inv(Math.acos(Math.min(1, base / p))), from = Math.max(base, low), out = [];
  if (low < base) out.push([low, width(from) * 1.03]);
  for (let i = 0; i <= 4; i++) { const p = from + (high - from) * i / 4; out.push([p, Math.max(0.003, width(p))]); }
  return out;
}
function outline(path, z, m, inner) {
  const f = flank(z, m, inner), back = [...f].reverse();
  for (let i = 0; i < z; i++) {
    const c = i * TAU / z;
    f.forEach(([p, w], k) => path[i || k ? "lineTo" : "moveTo"](...polar(p, c - w)));
    back.forEach(([p, w]) => path.lineTo(...polar(p, c + w)));
  }
  path.closePath(); return path;
}
const hole = (r, x = 0, y = 0) => { const p = new T.Path(); p.absarc(x, y, r, 0, TAU, true); return p; };
function cut(shape, depth, bevel, steps = 10) {
  const g = new T.ExtrudeGeometry(shape, { depth: depth - 2 * bevel, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelOffset: -bevel, bevelSegments: 1, curveSegments: steps });
  g.translate(0, 0, bevel - depth); return g;
}
/* A wheel with round lightening holes. */
export function wheel(z, m, { depth = 0.09, bevel = 0.008, bore = 0.05, holes = 6, at = 0.6, size = 0.17 } = {}) {
  const s = outline(new T.Shape(), z, m), r = m * z / 2; s.holes.push(hole(bore));
  for (let i = 0; i < holes; i++) s.holes.push(hole(r * size, ...polar(r * at, (i + 0.5) * TAU / holes)));
  return cut(s, depth, bevel);
}
/* The outer ring, with its teeth on the inside. The hollow of a ring is the shape of a wheel that would fill it. */
export function ring(z, m, outer, { depth = 0.1, bevel = 0.007 } = {}) {
  const s = new T.Shape(); s.absarc(0, 0, outer, 0, TAU); s.holes.push(outline(new T.Path(), z, m, true)); return cut(s, depth, bevel, 90);
}
/* How far gear 2 is turned when gear 1 is at angle a1 and gear 2 lies in direction dir from it. */
export const mesh = (a1, z1, z2, dir) => dir + Math.PI - Math.PI / z2 + (dir - a1) * z1 / z2;
/* The ring's hollow has a "tooth" wherever a planet's tooth sits, so the two share a phase in that direction. */
export const ringPhase = (planet, zp, zr, dir) => dir - (dir - planet) * zp / zr;
