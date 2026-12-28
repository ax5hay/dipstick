/* The cockpit's frame: a carbon dashboard with five instruments and a large built-in display. This file draws the
   frame only. What the display shows is ordinary page content laid over screen().

   Adding a part later (a selector, a covered button): give it a place in layout(), cut its seat in height() in
   relief.js, and add anything that moves to the scene in build(). */
import * as T from "../vendor/three.js";
import { mesh, ring, ringPhase, TAU, wheel } from "./gears.js";
import { BAKE, DIAL_F, DIAL_V, FRAME, GEAR_F, GEAR_V, HEIGHT, QUAD, SPOTS } from "./relief.js";

const RAD = Math.PI / 180, FROM = 190 * RAD, SWEEP = 200 * RAD, FACE = "Saira Cockpit";
const ACCENT = "#b98d4e"; // titanium nitride, on the screws and pins only
const HEAT = ["#1583ff", "#38a8ff", "#efe6d2", "#ff9a2a", "#ff4a12", "#ff1424"].map(c => new T.Color(c)), STOPS = [0, 0.4, 0.5, 0.7, 0.86, 1];

/* 0 is cold and blue, 0.5 is as it should be and nearly white, 1 is as hot as it may get and red. */
export function heat(t, out = new T.Color()) {
  const v = Math.min(1, Math.max(0, t));
  for (let i = 1; i < 6; i++) if (v <= STOPS[i]) return out.lerpColors(HEAT[i - 1], HEAT[i], (v - STOPS[i - 1]) / (STOPS[i] - STOPS[i - 1]));
  return out;
}
const around = (cold, right, hot) => v => v < right ? 0.5 * (v - cold) / (right - cold) : 0.5 + 0.5 * (v - right) / (hot - right);
const SIDE = {
  oil: { name: "Oil", unit: "°C", min: 30, max: 150, red: 135, minor: 10, figures: [60, 90, 120], digits: 0, warmth: around(30, 100, 138) },
  coolant: { name: "Coolant", unit: "°C", min: 30, max: 130, red: 115, minor: 10, figures: [60, 80, 100], digits: 0, warmth: around(30, 90, 118) },
  boost: { name: "Boost", unit: "bar", min: 0, max: 2, minor: 0.25, figures: [0.5, 1, 1.5], digits: 2, warmth: v => 0.15 + 0.6 * v / 2 },
  fuel: { name: "Fuel", unit: "L/h", min: 0, max: 20, minor: 2.5, figures: [5, 10, 15], digits: 1, warmth: v => 0.15 + 0.6 * v / 20 },
};
const ORDER = ["oil", "coolant", "rev", "boost", "fuel"];

let face; // the typeface is loaded once, however many times a cockpit is made
const loadFace = () => face ??= new FontFace(FACE, `url(${new URL("./saira.woff2", import.meta.url)})`, { weight: "100 900", stretch: "50% 125%" }).load().then(f => { document.fonts.add(f); });

export class Cockpit {
  constructor(canvas) {
    this.canvas = canvas; this.quality = 1; this.dirty = this.stale = true; this.dead = false; this.cost = [];
    this.still = matchMedia("(prefers-reduced-motion: reduce)");
    const r = this.renderer = new T.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
    r.toneMapping = T.ACESFilmicToneMapping; r.autoClear = false;
    this.shared = { uHalf: { value: new T.Vector2() }, uGlass: { value: new T.Vector4() }, uCorner: { value: 0.1 }, uRev: { value: new T.Vector3() }, uSideA: { value: new T.Vector4() }, uSideX: { value: new T.Vector3() }, uBand: { value: 0 }, uSpots: { value: Array.from({ length: SPOTS }, () => new T.Vector3()) } };
    this.dials = {}; for (const id of ORDER) this.dials[id] = { id, want: null, now: 0, spec: SIDE[id] };
    this.sweeping = 1; this.turn = 0; this.time = 0; this.light = new T.Vector2(); this.aim = new T.Vector2();
    this.build(); this.configure({ top: 8000, red: 6500 });
    this.onMove = e => { if (!this.still.matches) this.aim.set(e.clientX / innerWidth * 2 - 1, 1 - e.clientY / innerHeight * 2); };
    addEventListener("pointermove", this.onMove, { passive: true });
    this.resize(); loadFace().then(() => { if (!this.dead) { this.stale = true; this.readouts(true); } }, () => {});
  }

  /* Rev counter scale, in revolutions a minute. */
  configure({ top, red }) {
    const k = top / 1000, r = red / 1000, step = k > 9 ? 2 : 1;
    this.dials.rev.spec = { min: 0, max: k, red: r, minor: k > 9 ? 1 : k <= 5 ? 0.25 : 0.5, figures: Array.from({ length: Math.floor(k / step) + 1 }, (_, i) => i * step), digits: 0, warmth: v => v >= r ? 1 : 0.2 + 0.62 * (Math.max(0, v) / r) ** 1.8 };
    this.stale = this.dirty = true;
  }
  /* A number, or null for "not known". */
  set(values) {
    for (const id of ORDER) {
      const v = values[id === "rev" ? "rpm" : id]; if (v === undefined) continue;
      const d = this.dials[id], n = v === null || !Number.isFinite(v) ? null : v; if ((n === null) !== (d.want === null)) this.dirty = true; d.want = n;
    }
  }
  sweep() { if (!this.still.matches) { this.sweeping = 0; this.dirty = true; } }

  resize() {
    const W = this.canvas.clientWidth, H = this.canvas.clientHeight; if (!W || !H || this.dead) return;
    const dpr = Math.min(devicePixelRatio || 1, 2, Math.max(1, Math.sqrt(5.2e6 / (W * H)))) * this.quality; if (W === this.W && H === this.H && dpr === this.dpr) return;
    this.W = W; this.H = H; this.dpr = dpr; this.renderer.setPixelRatio(dpr); this.renderer.setSize(W, H, false); this.layout(); this.stale = this.dirty = true; this.settled = this.time + 0.18;
  }

  /* Everything is placed here. The glass comes first and in pixels, so that it falls on whole ones. */
  layout() {
    const { W, H } = this, u = this.unit = Math.min(W / 14.4, H / 9), w = W / u, h = H / u, s = this.shared;
    const side = Math.round((w > 15.2 ? 1.12 : 1.02) * u), foot = Math.round(0.3 * u), top = Math.round(H - foot - (5.72 + Math.max(0, h - 9) * 0.8) * u);
    const g = this.rect = { x: side, y: top, width: W - 2 * side, height: H - foot - top, radius: Math.round(0.1 * u) }, X = px => (px - W / 2) / u, Y = px => (H / 2 - px) / u;
    s.uHalf.value.set(w / 2, h / 2); s.uGlass.value.set(X(g.x + g.width / 2), Y(g.y + g.height / 2), g.width / u / 2, g.height / u / 2); s.uCorner.value = g.radius / u;
    const band = s.uBand.value = Y(g.y) + 0.27, R = 1.93, cy = band + 0.5; s.uRev.value.set(0, cy, R + 0.1);
    const inner = 2.42, outer = w / 2 - 0.22, room = outer - inner - 0.34, r = Math.min(1.16, room / 4 - 0.08), a = inner + 0.16 + room * 0.25, b = inner + 0.14 + room * 0.75, sy = band + 0.68;
    s.uSideA.value.set(a, b, sy, r); s.uSideX.value.set(inner, outer, sy + r + 0.05);
    const at = { oil: [-b, sy, r], coolant: [-a, sy, r], rev: [0, cy, R], boost: [a, sy, r], fuel: [b, sy, r] };
    for (const id of ORDER) { const d = this.dials[id]; [d.x, d.y, d.r] = at[id]; }
    // screws, only where a part is held: here, the display in its frame
    const G = s.uGlass.value, ex = G.z + 0.33, spots = [G.y + G.w - 0.3, G.y, G.y - G.w + 0.3].flatMap(y => [[ex, y], [-ex, y]]);
    s.uSpots.value.forEach((v, i) => spots[i] ? v.set(...spots[i], 0.08) : v.set(0, 0, 0));
    Object.assign(this.camera, { left: -w / 2, right: w / 2, top: h / 2, bottom: -h / 2 }); this.camera.updateProjectionMatrix(); this.place();
  }
  /* The glass, in CSS pixels from the canvas's top left corner. */
  screen() { return { ...this.rect }; }

  build() {
    this.camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 50); this.camera.position.z = 20;
    const quad = this.plane = new T.PlaneGeometry(2, 2), full = (fragmentShader, uniforms) => new T.ShaderMaterial({ vertexShader: QUAD, fragmentShader, uniforms: { ...this.shared, ...uniforms }, depthTest: false, depthWrite: false });
    this.mats = {
      height: full(HEIGHT, {}),
      bake: full(BAKE, { uZ: { value: null }, uPrint: { value: null }, uPx: { value: 0.01 }, uAccent: { value: new T.Color(ACCENT) }, uFine: { value: 1 } }),
      frame: full(FRAME, { uBase: { value: null }, uCoat: { value: null }, uShift: { value: new T.Vector2() }, uTexel: { value: new T.Vector2() } }),
    };
    this.flat = new T.Scene(); this.sheet = new T.Mesh(quad, this.mats.frame); this.sheet.frustumCulled = false; this.flat.add(this.sheet);
    this.printed = document.createElement("canvas"); this.print = new T.CanvasTexture(this.printed); this.print.generateMipmaps = false; this.print.minFilter = T.LinearFilter;
    this.scene = new T.Scene(); this.works = new T.Scene();
    for (const id of ORDER) {
      const d = this.dials[id], g = d.group = new T.Group(); this.scene.add(g);
      d.u = { uR: { value: 1 }, uV: { value: 0 }, uKnown: { value: 0 }, uFrom: { value: FROM }, uSweep: { value: SWEEP }, uBig: { value: id === "rev" ? 1 : 0 }, uC: { value: new T.Color() } };
      const hand = new T.Mesh(quad, new T.ShaderMaterial({ vertexShader: DIAL_V, fragmentShader: DIAL_F, uniforms: d.u, transparent: true, depthTest: false, depthWrite: false })); hand.renderOrder = 2; hand.frustumCulled = false; g.add(hand);
      d.canvas = document.createElement("canvas"); d.tex = new T.CanvasTexture(d.canvas); d.tex.generateMipmaps = false; d.tex.minFilter = T.LinearFilter; d.tex.colorSpace = T.SRGBColorSpace;
      d.panel = new T.Mesh(quad, new T.MeshBasicMaterial({ map: d.tex, transparent: true, depthTest: false, depthWrite: false, toneMapped: false })); d.panel.renderOrder = 3; g.add(d.panel);
    }
    this.gearbox();
  }

  /* An epicyclic gearbox, as in a modern transmission: the engine turns the small wheel in the middle, five planets
     run between it and a fixed ring, and what carries them turns slower by exactly the ratio of the teeth. */
  gearbox() {
    const ZS = 24, ZP = 21, ZR = 66, m = 2 * 1.3 / ZR, g = this.box = new T.Group(); this.teeth = { ZS, ZP, ZR };
    const metal = (tint, from = 0, to = 0) => new T.ShaderMaterial({ vertexShader: GEAR_V, fragmentShader: GEAR_F, uniforms: { uTint: { value: new T.Color(tint) }, uPocket: { value: new T.Vector2(from, to) } } }), steel = metal("#c3cad4", 0.13, 0.335), hub = metal("#aab1bc"), dark = metal("#6d737e"), gold = metal("#e6b264");
    const glow = new T.ShaderMaterial({ transparent: true, depthWrite: false, vertexShader: `varying vec2 p; void main() { p = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec2 p; void main() { float r = length(p), d = (r - 0.86) / 0.24; gl_FragColor = vec4(vec3(0.42, 0.58, 0.74) * exp(-d * d) * 0.8 + 0.006, 1.0 - smoothstep(1.36, 1.38, r)); }` });
    const back = new T.Mesh(new T.PlaneGeometry(2.8, 2.8), glow); back.position.z = -0.4; g.add(back);
    this.sun = new T.Mesh(wheel(ZS, m, { holes: 0, bore: 0.12 }), hub); this.ringGear = new T.Mesh(ring(ZR, m, 1.42), dark); g.add(this.sun, this.ringGear); this.planets = [];
    const shape = wheel(ZP, m, { holes: 7, at: 0.64, size: 0.15, bore: 0.07 }), pin = new T.CylinderGeometry(0.085, 0.085, 0.04, 28); pin.rotateX(Math.PI / 2);
    for (let i = 0; i < 5; i++) { const w = new T.Mesh(shape, steel), p = new T.Mesh(pin, gold); p.position.z = 0.03; g.add(w, p); this.planets.push({ w, p, r: m * (ZS + ZP) / 2 }); }
    this.works.add(g); this.gears(0);
  }
  gears(sun) {
    const { ZS, ZP, ZR } = this.teeth, carrier = sun * ZS / (ZS + ZR); this.sun.rotation.z = sun;
    this.planets.forEach(({ w, p, r }, i) => {
      const a = carrier + i * TAU / 5, t = mesh(sun, ZS, ZP, a); w.position.set(r * Math.cos(a), r * Math.sin(a), 0); w.rotation.z = t; p.position.x = w.position.x; p.position.y = w.position.y;
      if (i === 0) this.ringGear.rotation.z = ringPhase(t, ZP, ZR, a) % (TAU / ZR);
    });
  }

  /* Puts the moving parts where layout() says. */
  place() {
    const k = this.unit * this.dpr;
    for (const id of ORDER) {
      const d = this.dials[id], big = id === "rev", w = big ? 1.9 : d.r * 1.12, h = big ? 0.6 : 0.42;
      d.group.position.set(d.x, d.y, 1); d.u.uR.value = d.r; d.panel.scale.set(w / 2, h / 2, 1); d.panel.position.set(0, big ? -0.06 : -0.02, 0.1);
      d.canvas.width = Math.round(w * k); d.canvas.height = Math.round(h * k); d.tex.dispose();
    }
    this.box.position.set(this.dials.rev.x, this.dials.rev.y, 0); this.box.scale.setScalar(0.88); this.readouts(true);
  }

  /* Printed and engraved marks: what is red here glows white, green glows red, and blue is paint in an engraving. */
  drawPrint() {
    const c = this.printed, k = this.unit * this.dpr; c.width = Math.round(this.W * this.dpr); c.height = Math.round(this.H * this.dpr); this.print.dispose();
    const g = c.getContext("2d"); g.fillStyle = "#000"; g.fillRect(0, 0, c.width, c.height); g.globalCompositeOperation = "lighter"; g.textAlign = "center"; g.textBaseline = "alphabetic";
    const words = (text, x, y, size, col, weight, width) => { g.save(); g.translate(x, y); g.scale(0.01, 0.01); g.font = `${weight} ${size * 100}px "${FACE}", sans-serif`; g.fontStretch = width; g.fillStyle = col; g.fillText(text, 0, size * 35); g.restore(); };
    for (const id of ORDER) {
      const d = this.dials[id], s = d.spec, big = id === "rev", at = v => FROM - SWEEP * (v - s.min) / (s.max - s.min), hot = v => s.red !== undefined && v >= s.red - 1e-6;
      g.setTransform(k, 0, 0, k, c.width / 2 + d.x * k, c.height / 2 - d.y * k); const ro = d.r * 0.985 - (big ? 0.11 : 0.105), n = Math.round((s.max - s.min) / s.minor);
      for (let i = 0; i <= n; i++) {
        const v = s.min + i * s.minor, main = s.figures.some(f => Math.abs(f - v) < 1e-6), a = at(v), r1 = ro - (big ? (main ? 0.17 : 0.09) : (main ? 0.11 : 0.06));
        g.strokeStyle = hot(v) ? "#0f0" : main ? "#f00" : "#700"; g.lineWidth = big ? (main ? 0.034 : 0.016) : (main ? 0.024 : 0.012); g.beginPath(); g.moveTo(ro * Math.cos(a), -ro * Math.sin(a)); g.lineTo(r1 * Math.cos(a), -r1 * Math.sin(a)); g.stroke();
      }
      if (s.red !== undefined) { g.strokeStyle = "#0f0"; g.lineWidth = big ? 0.03 : 0.022; g.beginPath(); g.arc(0, 0, d.r * 0.985 + (big ? 0.035 : 0.03), -at(s.red), -at(s.max)); g.stroke(); }
      for (const f of s.figures) { const a = at(f), r = ro - (big ? 0.36 : 0.245); words(String(f), r * Math.cos(a), -r * Math.sin(a), big ? 0.32 : 0.17, hot(f) ? "#0f0" : "#e00", 600, "semi-expanded"); }
      if (!big) words(`${s.name}  ${s.unit}`, 0, 0.45, 0.18, "#00f", 600, "normal");
    }
    this.print.needsUpdate = true;
  }

  /* The numbers. Each is a small display of its own, and these are the only places outside the big one where text changes. */
  readouts(force = false) {
    for (const id of ORDER) {
      const d = this.dials[id], big = id === "rev", v = d.want, places = d.spec?.digits ?? 0;
      const near = d.toldValue != null && v !== null && Math.abs(v - d.toldValue) < (big ? 14 : 0.7 * 10 ** -places) && this.time - d.toldAt < 1.5; if (!force && near) continue;
      const text = v === null ? "--" : big ? String(Math.max(0, Math.round(v / 10) * 10)) : v.toFixed(places); if (!force && text === d.told) continue;
      d.told = text; d.toldValue = v; d.toldAt = this.time; const c = d.canvas, g = c.getContext("2d"), W = c.width, H = c.height;
      g.clearRect(0, 0, W, H); g.fillStyle = "#050608"; g.strokeStyle = "#2c3038"; g.lineWidth = Math.max(1, H * 0.022); g.beginPath(); g.roundRect(g.lineWidth / 2, g.lineWidth / 2, W - g.lineWidth, H - g.lineWidth, H * 0.14); g.fill(); g.stroke();
      const z = H * 0.93, y = H / 2 + z * 0.345; g.font = `600 ${z}px "${FACE}", sans-serif`; g.fontStretch = "normal"; g.fillStyle = v === null ? "#7d848f" : "#f3f7ff"; g.textAlign = "center"; g.fillText(text, W * (big ? 0.415 : 0.5), y);
      g.fontStretch = "normal"; if (big) { g.font = `500 ${H * 0.26}px "${FACE}", sans-serif`; g.fillStyle = "#9aa3b0"; g.textAlign = "right"; g.fillText("rpm", W * 0.965, y); }
      d.tex.needsUpdate = true; this.dirty = true;
    }
  }

  bake(fine) {
    const r = this.renderer, w = Math.round(this.W * this.dpr), h = Math.round(this.H * this.dpr), opt = { type: T.HalfFloatType, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false }, m = this.mats, b = m.bake.uniforms;
    if (this.kept?.width !== w || this.kept.height !== h) { this.kept?.dispose(); this.kept = new T.WebGLRenderTarget(w, h, { ...opt, count: 2 }); }
    this.drawPrint(); const z = new T.WebGLRenderTarget(w, h, opt), pass = (mat, to) => { this.sheet.material = mat; r.setRenderTarget(to); r.render(this.flat, this.camera); };
    pass(m.height, z); b.uZ.value = z.texture; b.uPrint.value = this.print; b.uPx.value = 1 / this.unit / this.dpr; b.uFine.value = fine ? (this.dpr > 1.4 ? 2 : 3) : 1; pass(m.bake, this.kept);
    r.setRenderTarget(null); z.dispose(); this.sheet.material = m.frame; m.frame.uniforms.uBase.value = this.kept.textures[0]; m.frame.uniforms.uCoat.value = this.kept.textures[1]; m.frame.uniforms.uTexel.value.set(1 / w, 1 / h); this.dirty = true; this.rough = !fine; this.stale = false;
  }

  /* Draws, if anything has changed. Returns whether it did. */
  frame(dt) {
    if (this.dead || !this.W) return false; dt = Math.min(0.1, Math.max(0, dt)); this.time += dt; const still = this.still.matches;
    if (this.stale) this.bake(this.time > this.settled); else if (this.rough && this.time > this.settled) this.bake(true);
    if (this.sweeping < 1) { this.sweeping = Math.min(1, this.sweeping + dt / 1.9); this.dirty = true; }
    const s = this.sweeping < 1 ? 0.5 - 0.5 * Math.cos(this.sweeping * TAU) : 0;
    for (const id of ORDER) {
      const d = this.dials[id], p = d.spec, v = d.want === null ? null : id === "rev" ? d.want / 1000 : d.want, t = v === null ? 0 : Math.min(1.01, Math.max(0, (v - p.min) / (p.max - p.min))), to = Math.max(t, s);
      let next = still ? to : d.now + (to - d.now) * (1 - Math.exp(-dt * (s ? 30 : 13))); if (Math.abs(to - next) < 1e-4) next = to; if (next !== d.now) this.dirty = true; d.now = next;
      d.u.uV.value = next; d.u.uKnown.value = v === null && !s ? 0 : 1; heat(p.warmth(p.min + (p.max - p.min) * next), d.u.uC.value);
    }
    this.readouts();
    const rpm = s ? s * 5000 : this.dials.rev.want ?? 0; if (!still && rpm > 0) { this.turn += rpm / 60 / 34 * TAU * dt; this.gears(-this.turn); this.dirty = true; }
    if (this.light.distanceToSquared(this.aim) > 1e-6) { this.light.lerp(this.aim, 1 - Math.exp(-dt * 5)); this.dirty = true; } this.mats.frame.uniforms.uShift.value.set(this.light.x * 2.2, this.light.y * -1.1);
    if (!this.dirty) return false; this.dirty = false; this.pace(dt);
    const r = this.renderer; r.setRenderTarget(null); r.clear(); r.render(this.flat, this.camera);
    // the gearbox stands behind the lower edge of its opening
    const edge = Math.round(this.H / 2 + (this.shared.uBand.value + 0.03) * this.unit); r.setScissor(0, edge, this.W, this.H - edge); r.setScissorTest(true); r.render(this.works, this.camera); r.setScissorTest(false);
    r.render(this.scene, this.camera); return true;
  }
  /* On a slow machine, fewer pixels. */
  pace(dt) {
    this.cost.push(dt); if (this.cost.length < 90) return; const mid = this.cost.sort((a, b) => a - b)[45]; this.cost = [];
    if (mid > 0.021 && this.quality > 0.55) { this.quality = Math.max(0.55, this.quality - 0.15); this.resize(); }
  }

  dispose() {
    if (this.dead) return; this.dead = true; removeEventListener("pointermove", this.onMove); this.kept?.dispose(); this.print.dispose(); this.plane.dispose(); Object.values(this.mats).forEach(m => m.dispose());
    for (const s of [this.scene, this.works]) s.traverse(o => { o.geometry?.dispose(); o.material?.map?.dispose(); o.material?.dispose(); });
    const r = this.renderer, gl = r.getContext(); r.resetState(); r.dispose(); // leave the canvas fit for another cockpit
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  }
}
