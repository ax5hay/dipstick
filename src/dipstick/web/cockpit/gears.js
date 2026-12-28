/* Shapes for the gear train behind the rev counter. Teeth are involute, at a 20 degree pressure angle, and tooth 0 is
   centred on angle 0. Parts lie in x and y, with their top face at z = 0. */
import * as T from "../vendor/three.js";

export const TAU = Math.PI * 2;
export const polar = (r, a) => [r * Math.cos(a), r * Math.sin(a)];
const PRESSURE = 20 * Math.PI / 180, inv = a => Math.tan(a) - a;

function tooth(z, m) {
  const r = m * z / 2, base = r * Math.cos(PRESSURE), root = r - 1.2 * m, tip = r + 0.94 * m, half = Math.PI / (2 * z) * 0.95 + inv(PRESSURE), width = p => half - inv(Math.acos(Math.min(1, base / p))), from = Math.max(base, root), flank = [];
  if (root < base) flank.push([root, width(from) * 1.04]);
  for (let i = 0; i <= 5; i++) { const p = from + (tip - from) * i / 5; flank.push([p, Math.max(0.05 * m, width(p))]); }
  return { root, flank };
}
const circle = r => { const p = new T.Path(); p.absarc(0, 0, r, 0, TAU, true); return p; };
export function plate(shape, depth, bevel, steps = 8) {
  const g = new T.ExtrudeGeometry(shape, { depth: depth - 2 * bevel, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelOffset: -bevel, bevelSegments: 2, curveSegments: steps });
  g.translate(0, 0, bevel - depth); return g;
}
/* An opening between two spokes, with rounded corners. */
function opening(ri, ro, a, b, w, round) {
  const lo = Math.asin(Math.min(0.95, w / 2 / ri)), hi = Math.asin(w / 2 / ro), pts = [polar(ri, a + lo)];
  for (let i = 0; i <= 10; i++) pts.push(polar(ro, a + hi + (b - a - 2 * hi) * i / 10));
  pts.push(polar(ri, b - lo)); if (b - a - 2 * lo > 0.3) for (let i = 1; i < 5; i++) pts.push(polar(ri, b - lo - (b - a - 2 * lo) * i / 5));
  const s = new T.Path(), n = pts.length;
  pts.forEach((p, i) => {
    const q = pts[(i + n - 1) % n], t = pts[(i + 1) % n], la = Math.hypot(q[0] - p[0], q[1] - p[1]), lb = Math.hypot(t[0] - p[0], t[1] - p[1]), ra = Math.min(round, la / 2) / la, rb = Math.min(round, lb / 2) / lb;
    s[i ? "lineTo" : "moveTo"](p[0] + (q[0] - p[0]) * ra, p[1] + (q[1] - p[1]) * ra); s.quadraticCurveTo(p[0], p[1], p[0] + (t[0] - p[0]) * rb, p[1] + (t[1] - p[1]) * rb);
  });
  s.closePath(); return s;
}
export function gear(z, m, { depth = 0.08, spokes = 5, spoke = 0.06, rim = 0.08, hub = 0.14, bore = 0.03, bevel = 0.008 } = {}) {
  const { flank, root } = tooth(z, m), s = new T.Shape();
  for (let i = 0; i < z; i++) {
    const c = i * TAU / z; flank.forEach(([p, w], k) => s[i || k ? "lineTo" : "moveTo"](...polar(p, c - w))); [...flank].reverse().forEach(([p, w]) => s.lineTo(...polar(p, c + w)));
  }
  s.closePath(); s.holes.push(circle(bore));
  for (let i = 0; i < spokes; i++) s.holes.push(opening(hub, root - rim, i * TAU / spokes, (i + 1) * TAU / spokes, spoke, 0.028));
  return plate(s, depth, bevel);
}
/* The piece of a large gear that swings to turn the needle. */
export function sector(z, m, arc, { depth = 0.06, rim = 0.06, hub = 0.1, arm = 0.05, bevel = 0.007 } = {}) {
  const { flank, root } = tooth(z, m), s = new T.Shape(), n = Math.round(arc / TAU * z / 2), a = n * TAU / z;
  s.absarc(0, 0, hub, arc / 2 + 1, TAU - arc / 2 - 1);
  for (let i = -n; i <= n; i++) { const c = i * TAU / z; flank.forEach(([p, w]) => s.lineTo(...polar(p, c - w))); [...flank].reverse().forEach(([p, w]) => s.lineTo(...polar(p, c + w))); }
  s.closePath(); s.holes.push(circle(0.03), opening(hub + 0.05, root - rim, -a, 0, arm, 0.025), opening(hub + 0.05, root - rim, 0, a, arm, 0.025));
  return plate(s, depth, bevel);
}
/* A bridge: round at each end and drawn in at the waist. */
export function bridge(a, b, ra, rb, waist = 0.6, depth = 0.07, bevel = 0.014) {
  const d = Math.atan2(b[1] - a[1], b[0] - a[0]), s = new T.Shape(), q = 0.42, mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], n = [-Math.sin(d), Math.cos(d)], w = Math.min(ra, rb) * waist;
  s.absarc(...a, ra, d + Math.PI / 2 - q, d - Math.PI / 2 + q + TAU); let e = polar(rb, d - Math.PI / 2 - q); s.quadraticCurveTo(mid[0] - n[0] * w, mid[1] - n[1] * w, b[0] + e[0], b[1] + e[1]);
  s.absarc(...b, rb, d - Math.PI / 2 - q, d + Math.PI / 2 + q); e = polar(ra, d + Math.PI / 2 - q); s.quadraticCurveTo(mid[0] + n[0] * w, mid[1] + n[1] * w, a[0] + e[0], a[1] + e[1]);
  return plate(s, depth, bevel, 24);
}
/* A profile of [radius, z] points turned into a ring, with every edge kept sharp. The profile runs from the outside,
   over the top, to the inside. */
export function turned(profile, steps = 96) {
  const at = [], normal = [];
  for (let i = 0; i + 1 < profile.length; i++) {
    const [r0, z0] = profile[i], [r1, z1] = profile[i + 1], l = Math.hypot(r1 - r0, z1 - z0) || 1, nr = (z1 - z0) / l, nz = (r0 - r1) / l;
    for (let k = 0; k < steps; k++) {
      const a = k * TAU / steps, b = (k + 1) * TAU / steps, quad = [[r0, z0, a], [r0, z0, b], [r1, z1, b], [r0, z0, a], [r1, z1, b], [r1, z1, a]];
      for (const [r, z, t] of quad) { at.push(...polar(r, t), z); normal.push(...polar(nr, t), nz); }
    }
  }
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(at, 3)); g.setAttribute("normal", new T.Float32BufferAttribute(normal, 3)); g.setAttribute("uv", new T.Float32BufferAttribute(new Float32Array(at.length / 3 * 2), 2)); return g;
}
export function spiral(r0, r1, turns, w = 0.005) {
  const s = new T.Shape(), n = turns * 40, at = i => [r0 + (r1 - r0) * i / n, i / 40 * TAU];
  for (let i = 0; i <= n; i++) { const [r, a] = at(i); s[i ? "lineTo" : "moveTo"](...polar(r + w, a)); } for (let i = n; i >= 0; i--) { const [r, a] = at(i); s.lineTo(...polar(r - w, a)); }
  return plate(s, 0.02, 0.001, 1);
}
/* How far gear 2 is turned when gear 1 is at angle a1 and gear 2 lies in direction dir from it. */
export const mesh = (a1, z1, z2, dir) => dir + Math.PI - Math.PI / z2 + (dir - a1) * z1 / z2;
