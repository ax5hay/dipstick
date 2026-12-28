/* The frame's still parts, worked out for each pixel from a drawing in distances rather than from a mesh. That keeps
   edges sharp at any size. It is drawn once per size, and kept; each frame then only adds what the strip lights do on
   the lacquer. Lengths are in units of about 100 pixels; the panel faces +z. */

export const COMMON = `
uniform vec2 uHalf; uniform vec4 uGlass; uniform float uCorner; uniform vec3 uRev; uniform vec4 uSideA; uniform vec3 uSideX; uniform float uBand; 
const float PI = 3.14159265;
float hash(vec2 p) { p = fract(p * vec2(234.34, 435.345)); p += dot(p, p + 34.23); return fract(p.x * p.y); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float plane(vec2 p, vec2 a, float deg) { float t = radians(deg); return dot(p - a, vec2(cos(t), sin(t))); }
float rect(vec2 p, vec2 h, float r) { vec2 q = abs(p) - h + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }

float smax(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return max(a, b) + h * h * k * 0.25; }
/* The opening of the rev counter: an arch standing on the band line. */
float arch(vec2 p, float grow) { return smax(length(p - uRev.xy) - uRev.z - grow, uBand - grow - p.y, 0.14); }
/* The openings at the sides: long low wedges, two dials in each. uSideX = inner x, outer x, top at the outer end. */
float wedge(vec2 p, float grow) {
  vec2 q = vec2(abs(p.x), p.y), k = vec2(uSideX.y, uBand + 0.62); float d = uBand - grow - p.y;
  d = smax(d, plane(q, vec2(uSideX.y, uSideX.z), 91.5) - grow, 0.16); d = smax(d, length(vec2(q.x, q.y) - uRev.xy) * -1.0 + uRev.z + 0.17 - grow, 0.12);
  d = smax(d, plane(q, k, 22.0) - grow, 0.2); return smax(d, plane(q, k, -34.0) - grow, 0.16); }
float openings(vec2 p) { return min(arch(p, 0.0), wedge(p, 0.0)); }
float glass(vec2 p) { return rect(p - uGlass.xy, uGlass.zw, uCorner); }
/* The top edge of the dashboard against the dark. */
float hood(vec2 p) { vec2 q = vec2(abs(p.x), p.y); return -smax(-length(p - uRev.xy) + uRev.z + 0.25, -plane(q, vec2(uSideX.y, uSideX.z + 0.26), 91.5), 0.9); }

/* 0 dark behind, 1 carbon, 2 bright metal, 3 dark metal, 4 dial floor, 5 rubber */
float height(vec2 p, out float kind) {
  float h = hood(p), o = openings(p), g = glass(p); kind = 1.0;
  if (h > 0.0) { kind = 0.0; return -3.0; }
  float e = -h, q0 = 0.22 - min(e, 0.22), z = 0.7 * (sqrt(max(0.0, 0.0484 - q0 * q0)) - 0.22) - max(0.0, e - 0.22) * 0.03; // a rounded lip, then a long fall
  float fold = abs(p.x) - (uGlass.z + 0.56) - 0.12 * (p.y - uGlass.y); z -= 0.2 * (fold + sqrt(fold * fold + 0.004)); // the ends turn away
  float crown = (abs(p.x) - uGlass.z - 0.36) / 0.62; if (p.y < uBand) z -= 0.1 * crown * crown * smoothstep(-0.2, 1.8, uBand - p.y);                // and the cheeks are full
  z -= max(0.0, uGlass.y - uGlass.w - 0.14 - p.y) * 0.55;
  float a0 = max(0.0, 0.13 - o), b0 = max(0.0, 0.2 - g); z -= a0 * a0 * 4.2 + b0 * b0 * 2.6;                                   // cut back to each opening
  if (g < 0.1) { kind = 3.0; z = -0.05 - max(0.0, g - 0.078) * 0.9 - max(0.0, 0.034 - g) * 0.9; if (g < 0.012) { kind = 5.0; z = -0.16; } return z; }
  if (o < 0.03) { kind = 2.0; z = -0.03 - max(0.0, o - 0.014) * 0.9 - max(0.0, 0.002 - o) * 0.9; if (o < -0.028) { kind = 4.0; z = -0.62; } return z; }
  return z; }

/* The garage: dark, with hard strip lights across the ceiling and two standing at each side. */
float tube(float d, float half_, float soft) { return (1.0 - smoothstep(-soft, soft, abs(d) - half_)) * half_ / (half_ + soft * 0.55); }
vec3 room(vec3 r, vec3 p, float rough, vec2 shift) {
  vec3 c = vec3(0.012, 0.0125, 0.014) + vec3(0.03, 0.032, 0.036) * smoothstep(-0.4, 1.0, r.y) + vec3(0.62, 0.68, 0.76) * exp(-pow((r.y - 0.34) / 0.2, 2.0)); float f = 0.012 + rough * 1.5;
  if (r.y > 0.015) {
    float t = (10.0 - p.y) / r.y; vec3 q = p + r * t; q.z += shift.y; q.x += shift.x; float s = f * t * 0.5, in_ = 1.0 - smoothstep(15.0 - s, 15.0 + s, abs(q.x));
    float a = tube(q.z - 0.7, 0.45, s) + tube(q.z - 4.6, 0.3, s) + tube(q.z - 10.5, 0.42, s) * 0.9 + tube(q.z - 21.0, 0.6, s) * 0.7; c += vec3(0.93, 0.97, 1.0) * a * in_ * 7.0; }
  if (abs(r.x) > 0.02) {
    float t = (13.0 - p.x * sign(r.x)) / abs(r.x); vec3 q = p + r * t; q.z += shift.x * sign(r.x) * 0.6; float s = f * t * 0.5, in_ = 1.0 - smoothstep(7.0 - s, 7.0 + s, abs(q.y - 1.0));
    c += vec3(0.93, 0.97, 1.0) * (tube(q.z - 3.2, 0.14, s) + tube(q.z - 9.0, 0.16, s) * 0.8 + tube(q.z - 30.0, 0.45, s) * 0.7) * in_ * 5.0; }
  return c; }
`;

export const QUAD = `varying vec2 u; void main() { u = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

export const HEIGHT = `varying vec2 u; ${COMMON}
void main() { float k; vec2 p = (u * 2.0 - 1.0) * uHalf; gl_FragColor = vec4(height(p, k), 0.0, 0.0, 1.0); }`;

export const BAKE = `
layout(location = 1) out vec4 outCoat;
varying vec2 u; ${COMMON}
uniform sampler2D uZ; uniform sampler2D uPrint; uniform float uPx; uniform int uFine;
float at(vec2 p) { return texture2D(uZ, p / uHalf * 0.5 + 0.5).r; }
/* How much of the room this point can see, and whether the key light reaches it. */
float open(vec2 p, float z) {
  float s = 0.0;
  for (int i = 0; i < 14; i++) { float a = (float(i) + 0.5) / 14.0 * 2.0 * PI, top = 0.0; vec2 d = vec2(cos(a), sin(a));
    for (int k = 1; k <= 8; k++) { float q = float(k) / 8.0, r = 0.012 + 0.95 * q * q, e = at(p + d * r) - z - 0.004; top = max(top, e / sqrt(e * e + r * r)); }
    s += top * top; }
  return 1.0 - s / 14.0; }
float lit(vec2 p, float z, vec3 l) {
  float s = 1.0;
  for (int k = 1; k <= 18; k++) { float t = 0.03 * float(k) * (1.0 + 0.05 * float(k)), e = at(p + l.xy * t) - (z + l.z * t) - 0.006; s = min(s, 1.0 - smoothstep(0.0, 0.05 + 0.1 * t, e)); }
  return s; }

/* 2x2 twill at the size of the real thing, with the small errors a hand-laid cloth has. */
const float TOW = 0.042;
vec3 weave(vec2 p, vec3 n, float z) {
  float side = p.x < 0.0 ? -1.0 : 1.0; vec2 q = vec2(abs(p.x), p.y);
  q += (vec2(noise(q * 1.7), noise(q * 1.7 + 31.0)) - 0.5) * 0.07 + (vec2(noise(q * 9.0 + 5.0), noise(q * 9.0 + 77.0)) - 0.5) * 0.012; q /= TOW;
  vec2 cell = floor(q), f = fract(q); float st = mod(cell.x + cell.y, 4.0); bool warp = st < 2.0;
  float across = (warp ? f.x : f.y) - 0.5, along = warp ? (st + f.y) * 0.5 - 0.5 : (st - 2.0 + f.x) * 0.5 - 0.5, run = floor((cell.x + cell.y) / 4.0);
  float tow = 0.6 * hash(warp ? vec2(cell.x, 3.0) : vec2(cell.y, 91.0)) + 0.4 * hash(warp ? vec2(cell.x, run) : vec2(run, cell.y + 7.0));
  float hair = noise(warp ? vec2(q.x * 9.0, q.y * 0.6) : vec2(q.y * 9.0, q.x * 0.6)) - 0.5;
  vec3 fx = vec3(side, 0.0, 0.0), fy = vec3(0.0, 1.0, 0.0), dir = warp ? fy : fx, cr = warp ? fx : fy;
  vec3 tilt = normalize(n + cr * (across * 0.7 + hair * 0.25) + dir * along * 0.35 + cr * (tow - 0.5) * 0.16); dir = normalize(dir - tilt * dot(dir, tilt));
  vec3 c = vec3(0.0), P = vec3(p, z), v = vec3(0.0, 0.0, 1.0);
  for (int i = 0; i < 4; i++) {
    vec4 L = i == 0 ? vec4(-4.0, 9.0, 5.0, 0.62) : i == 1 ? vec4(7.0, 7.0, 8.0, 0.45) : i == 2 ? vec4(-11.0, 1.0, 6.0, 0.1) : vec4(12.0, -1.0, 7.0, 0.08);
    vec3 l = normalize(L.xyz - P), h = normalize(l + v); float th = dot(dir, h); c += vec3(0.86, 0.92, 1.0) * L.w * pow(max(0.0, 1.0 - th * th), 16.0) * max(0.0, dot(tilt, l)); }
  float gap = smoothstep(0.5, 0.36, abs(across)) * smoothstep(0.5, 0.42, abs(along));
  return (c * 0.12 + 0.0007) * (0.6 + 0.6 * tow) * (1.0 + 0.7 * hair) * mix(0.55, 1.0, gap) * (warp ? 0.5 : 1.25) * (0.55 + 0.9 * noise(p * 0.8 + 4.0)); }

/* Racing stripes, one wide and one narrow, leaning as they do on the display: they run on from one to the other. */
vec2 livery(vec2 p) { float x = p.x - p.y * 0.4452, e = 0.006; return vec2(smoothstep(1.0 - e, 1.0 + e, x) - smoothstep(3.46 - e, 3.46 + e, x), smoothstep(3.62 - e, 3.62 + e, x) - smoothstep(3.94 - e, 3.94 + e, x)); }
/* What stands behind the dashboard: a dark blue wall with the same stripes. */
vec3 behind(vec2 p) {
  float up = max(p.y - uSideX.z, 0.0); vec2 s = livery(p); vec3 c = mix(vec3(0.004, 0.011, 0.018), vec3(0.012, 0.042, 0.068), exp(-up * 0.9) * exp(-p.x * p.x * 0.02));
  return c + vec3(0.03, 0.085, 0.13) * s.x + vec3(0.5, 0.1, 0.012) * s.y; }

void shade(vec2 p, float ao, float sun, out vec3 col, out vec4 coat) {
  float k, k2, z = height(p, k), e = 0.0045; coat = vec4(0.0);
  if (k < 0.5) { col = behind(p); return; }
  float zx = height(p + vec2(e, 0.0), k2) - height(p - vec2(e, 0.0), k2), zy = height(p + vec2(0.0, e), k2) - height(p - vec2(0.0, e), k2);
  vec3 n = normalize(vec3(clamp(vec2(-zx, -zy) / (2.0 * e), -2.4, 2.4), 1.0)), P = vec3(p, z), v = vec3(0.0, 0.0, 1.0);
  if (k < 1.5) {
    col = weave(p, n, z); vec2 s = livery(p); float k0 = dot(col, vec3(0.333)); col = mix(col, vec3(0.012, 0.035, 0.052) + k0 * vec3(0.5, 0.95, 1.2), s.x * 0.7); col = mix(col, vec3(0.42, 0.075, 0.008) * (0.75 + 6.0 * k0), s.y); col *= mix(0.25, 1.0, sun) * ao; vec2 wave = (vec2(noise(p * 1.3), noise(p * 1.3 + 50.0)) - 0.5) * 0.016;
    coat = vec4(normalize(n + vec3(wave, 0.0)).xy, 1.0, ao * mix(0.35, 1.0, sun)); return; }
  if (k < 3.5) {
    float rough = 0.24; vec3 tint = vec3(0.1, 0.125, 0.15);
    n = normalize(n + vec3(0.0, noise(vec2(p.x * 3.0, p.y * 260.0)) - 0.5, 0.0) * 0.06);
    col = tint * (room(reflect(-v, n), P, rough, vec2(0.0)) + 0.05 + 0.1 * max(0.0, dot(n, normalize(vec3(-0.3, 0.8, 0.5))))) * ao * mix(0.5, 1.0, sun); return; }
  if (k > 4.5) { col = vec3(0.0025) * ao; return; }
  // dial floor: a dark blue display
  float ax = abs(p.x); vec2 c = length(p - uRev.xy) < uRev.z + 0.08 ? uRev.xy : vec2(sign(p.x) * (abs(ax - uSideA.x) < abs(ax - uSideA.y) ? uSideA.x : uSideA.y), uSideA.z), q = p - c; float r = length(q), a = atan(q.y, q.x);
  float fan = 0.5 + 0.5 * cos((a - 1.57) * 2.0); col = vec3(0.0032, 0.0088, 0.0142) + vec3(0.005, 0.011, 0.016) * pow(fan, 3.0) * (0.75 + 0.5 * noise(vec2(r * 190.0, a * 2.0))); col *= 0.35 + 0.65 * ao; }

void main() {
  vec2 mid = (u * 2.0 - 1.0) * uHalf; if (glass(mid) < -0.05) { gl_FragColor = vec4(0.0); outCoat = vec4(0.0); return; }
  float z = at(mid), ao = open(mid, z), sun = lit(mid, z, normalize(vec3(-0.25, 0.8, 0.75)));
  vec3 sum = vec3(0.0); vec4 coat = vec4(0.0);
  for (int j = 0; j < 3; j++) for (int i = 0; i < 3; i++) {
    if (i >= uFine || j >= uFine) continue; vec2 o = (vec2(i, j) + 0.5) / float(uFine) - 0.5; vec3 c; vec4 k;
    shade(mid + o * uPx, ao, sun, c, k); sum += min(c, vec3(4.0)); coat += k; }
  float w = float(uFine * uFine); sum /= w; coat /= w; vec4 pr = texture2D(uPrint, u);
  sum = mix(sum, vec3(0.62, 0.65, 0.7), pr.b); sum += pr.r * vec3(0.8, 0.88, 1.0) * 1.1 + pr.g * vec3(1.0, 0.045, 0.03) * 1.25;
  float d = min(abs(openings(mid) - 0.004), abs(glass(mid) - 0.03)); gl_FragColor = vec4(sum, exp(-d * d / 0.00007) + 0.1 * exp(-d * d / 0.004)); outCoat = coat; }`; // alpha: the thin light round each opening

export const TONE = `vec3 tone(vec3 c) { c *= 1.05; c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14); return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)); }`;

export const FRAME = `varying vec2 u; ${COMMON} ${TONE}
uniform sampler2D uBase; uniform sampler2D uCoat; uniform vec2 uShift; uniform vec2 uTexel; uniform vec3 uEdge, uRevC;
vec2 lean(vec2 o) { vec4 k = texture2D(uCoat, u + o * uTexel); return k.xy / max(k.z, 0.01); }
void main() {
  vec2 p = (u * 2.0 - 1.0) * uHalf; if (glass(p) < -0.02) { gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0); return; }
  vec4 base = texture2D(uBase, u); vec3 c = base.rgb; vec4 k = texture2D(uCoat, u);
  if (k.z > 0.01) {
    vec2 t = (lean(vec2(0.0)) * 2.0 + lean(vec2(1.0, 0.0)) + lean(vec2(-1.0, 0.0)) + lean(vec2(0.0, 1.0)) + lean(vec2(0.0, -1.0))) / 6.0; // a pixel's share of a bend, so that thin reflections stay whole
    float bend = length(lean(vec2(1.5, 0.0)) - lean(vec2(-1.5, 0.0))) + length(lean(vec2(0.0, 1.5)) - lean(vec2(0.0, -1.5))); vec3 n = vec3(t, sqrt(max(0.0, 1.0 - dot(t, t)))), r = reflect(vec3(0.0, 0.0, -1.0), n); float f = 0.045 + 0.955 * pow(1.0 - n.z, 5.0);
    c = c * (1.0 - f) + room(r, vec3(p, 0.0), 0.012 + 0.9 * bend, uShift) * f * k.w * 2.1; }
  c += mix(uEdge * 0.55, uRevC, (1.0 - smoothstep(uRev.z, uRev.z + 0.35, abs(p.x))) * step(uBand - 0.12, p.y)) * base.a * 0.9;
  gl_FragColor = vec4(tone(c) + (hash(gl_FragCoord.xy) - 0.5) / 255.0, 1.0); }`;

/* One dial's moving part: the lit band, the needle and its glow. Drawn over the baked face. */
export const DIAL_V = `varying vec2 q; uniform float uR; void main() { q = position.xy * uR * 1.2; gl_Position = projectionMatrix * modelViewMatrix * vec4(q, 0.0, 1.0); }`;
export const DIAL_F = `varying vec2 q; ${TONE} uniform float uR, uV, uKnown, uFrom, uSweep, uBig; uniform vec3 uC;
float seg(vec2 p, float a, float b, float wa, float wb) { float t = clamp((p.x - a) / (b - a), 0.0, 1.0); return max(abs(p.y) - mix(wa, wb, t), max(a - p.x, p.x - b)); }
void main() {
  float px = fwidth(q.x), r = length(q), a = atan(q.y, q.x); if (a < -1.8) a += 6.2831853; float t = (uFrom - a) / uSweep; bool big = uBig > 0.5;
  float outer = uR * 0.985, w = big ? 0.12 : 0.095, d = max(r - outer, outer - w - r), lane = (1.0 - smoothstep(-px, px, d)) * step(0.0, t) * step(t, 1.0);
  float on = lane * (1.0 - smoothstep(-px / r, px / r, (t - uV) * uSweep)) * uKnown, off = lane * (1.0 - on);
  float th = uFrom - uV * uSweep; vec2 p = mat2(cos(th), -sin(th), sin(th), cos(th)) * q; float A = big ? -0.1 : uR * 0.76, B = outer + 0.02;
  float nd = seg(p, A, B, big ? 0.062 : 0.036, big ? 0.026 : 0.016), body = 1.0 - smoothstep(-px, px, nd), edge = 1.0 - smoothstep(-px, px, nd - 0.018);
  float glow = uKnown * (exp(-max(max(nd, big ? 0.5 * uR - p.x : 0.0), 0.0) * 17.0) * 0.34 + exp(-max(d, 0.0) * 16.0) * 0.16 * step(0.0, t) * step(t, uV)), shadow = 1.0 - smoothstep(0.0, 0.1, seg(p + vec2(0.0, 0.03), A, B, 0.03, 0.03));
  vec3 c = uC * on * (0.62 + 0.5 * smoothstep(0.06, 0.0, (uV - t) * uSweep)) + vec3(0.013, 0.032, 0.046) * off + uC * glow; float al = max(max(on, off * 0.9), max(shadow * 0.55, glow));
  c = mix(c, vec3(0.002), edge * (1.0 - body)); al = max(al, edge);
  // the rev needle is a dark blade with a lit half; the others are lit from end to end
  vec3 light = mix(vec3(0.16, 0.2, 0.23), mix(uC * 0.95, vec3(1.5), smoothstep(0.012, 0.0, abs(p.y)) * 0.45), uKnown), blade = p.y > 0.0 ? vec3(0.16, 0.19, 0.22) : vec3(0.02, 0.026, 0.032);
  float lit = big ? (1.0 - smoothstep(-px, px, nd + 0.012)) * smoothstep(0.5 * uR - px, 0.5 * uR + px, p.x) : 1.0; c = mix(c, mix(blade, light, lit), body);
  if (al < 0.003) discard; gl_FragColor = vec4(tone(c), al); }`;
