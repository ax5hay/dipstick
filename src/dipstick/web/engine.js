/* The engine: a four-cylinder diesel cut open the way museums do it, moving with the readings.
   Sizes are in units of one cylinder spacing. The crank runs along x, up is y, the viewer is at +z. */
import * as T from "./vendor/three.js";

const CYL = [-1.5, -0.5, 0.5, 1.5];
const FIRE = [0, 540, 180, 360]; // firing order 1-3-4-2, in degrees of the two-turn cycle
const THROW = 0.4, ROD = 1.25, DECK = 2.0, BORE = 0.4;
const RAD = Math.PI / 180;
export const SLOWED = 12;

const V = (x, y, z) => new T.Vector3(x, y, z);
const clamp = T.MathUtils.clamp;

/* Colour means heat: powder blue when cold, then sand, orange and red. */
const TEMPER = ["#7fb8d8", "#f3c878", "#f4691f", "#e01f2d"].map(c => new T.Color(c));
export function heat(value, [cold, warm, hot, extreme], out = new T.Color()) {
  const stops = [cold, warm, hot, extreme];
  if (value === null || value <= cold) return out.copy(TEMPER[0]);
  for (let i = 1; i < 4; i++) if (value <= stops[i]) { const t = (value - stops[i - 1]) / (stops[i] - stops[i - 1]); return out.lerpColors(TEMPER[i - 1], TEMPER[i], i === 1 ? T.MathUtils.smoothstep(t, 0.6, 0.68) : t); } // blue and sand make grey in between, so pass through it quickly
  return out.copy(TEMPER[3]);
}
export const SCALE = { coolant: [20, 90, 110, 125], oil: [20, 95, 122, 140], exhaust: [20, 200, 450, 750], air: [15, 60, 110, 160] };

/* Where the camera goes for each part, and where its label is pinned. */
export const VIEWS = {
  all: { at: V(1.15, 1.3, -0.4), from: V(-3.7, 4.4, 17.2) },
  turbo: { at: V(3.0, 2.95, -0.4), from: V(2.2, 3.9, 6.4), pin: V(3.05, 3.1, 0.35) },
  cylinders: { at: V(0, 1.5, 0), from: V(-1.6, 2.4, 9.0), pin: V(-0.5, 1.75, 0.45) },
  fuel: { at: V(0.1, 2.85, 0), from: V(-2.4, 4.6, 6.6), pin: V(-1.72, 3.28, 0.34) },
  coolant: { at: V(-0.4, 1.7, -0.1), from: V(-2.6, 2.6, 8.4), pin: V(1.0, 1.35, 0.05) },
  oil: { at: V(-0.2, -0.35, 0), from: V(-2.6, 1.3, 8.6), pin: V(-0.9, -0.95, 0.66) },
  exhaust: { at: V(1.4, 2.9, -1.0), from: V(3.2, 5.6, 6.4), pin: V(1.0, 3.18, -0.9) },
  filter: { at: V(4.0, 0.8, -1.2), from: V(2.6, 2.1, 6.0), pin: V(4.1, 0.9, -0.7) },
  charging: { at: V(-2.35, 1.3, 0.5), from: V(-4.6, 2.5, 6.4), pin: V(-2.35, 1.25, 1.1) },
};

export class Engine {
  constructor(canvas, onPick) {
    this.canvas = canvas; this.onPick = onPick;
    this.now = { rpm: 0, boost: 0, torque: 0, coolant: 20, oil: 20, exhaust: 20, filter: 20, air: 20, volts: 0 };
    this.want = { ...this.now };
    this.angle = 0; this.spin = 0; this.shift = 0; this.view = "all";
    this.still = matchMedia("(prefers-reduced-motion: reduce)").matches;

    const r = this.renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true });
    r.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    r.toneMapping = T.ACESFilmicToneMapping; r.shadowMap.enabled = true; r.shadowMap.type = T.PCFShadowMap;
    this.scene = new T.Scene();
    this.scene.environment = new T.PMREMGenerator(r).fromScene(new T.RoomEnvironment(), 0.03).texture;
    this.camera = new T.PerspectiveCamera(27, 1, 0.1, 60);
    this.camera.position.copy(VIEWS.all.from);

    const c = this.controls = new T.OrbitControls(this.camera, canvas);
    c.enableDamping = true; c.enablePan = false; c.enableZoom = false; // the page itself has to scroll
    c.minPolarAngle = 0.7; c.maxPolarAngle = 1.62; c.target.copy(VIEWS.all.at);
    c.addEventListener("start", () => { this.flight = null; });

    this.key = new T.DirectionalLight("#ffffff", 2.2); this.key.position.set(-4, 9, 7); this.key.target.position.set(1, 0, 0);
    Object.assign(this.key.shadow.camera, { left: -7, right: 7, top: 7, bottom: -5, near: 1, far: 26 });
    this.key.castShadow = true; this.key.shadow.mapSize.set(2048, 2048); this.key.shadow.bias = -0.0004; this.key.shadow.normalBias = 0.02; this.key.shadow.radius = 5;
    this.scene.add(this.key, this.key.target);
    this.rim = new T.DirectionalLight("#dfeaf2", 1.1); this.rim.position.set(7, 4, -6); this.scene.add(this.rim);
    this.floor = new T.Mesh(new T.PlaneGeometry(60, 60), new T.ShadowMaterial({ opacity: 0.2 }));
    this.floor.rotation.x = -Math.PI / 2; this.floor.position.y = -1.42; this.floor.receiveShadow = true; this.scene.add(this.floor);

    this.glow = new T.Mesh(new T.PlaneGeometry(17, 9), new T.MeshBasicMaterial({ map: halo(), transparent: true, depthWrite: false, opacity: 0 }));
    this.glow.rotation.x = -Math.PI / 2; this.glow.position.set(1.1, -1.4, -0.2); this.scene.add(this.glow);
    this.build(); this.pointer(); this.theme("race");
  }

  /* ---------- making it ---------- */
  build() {
    const std = o => new T.MeshStandardMaterial(o);
    const m = this.mat = {
      cast: std({ color: "#7d868c", metalness: 0.75, roughness: 0.5 }),
      cut: std({ color: "#eef1f1", metalness: 0, roughness: 0.75 }), // cut faces are painted, as on a museum engine
      steel: std({ color: "#cfd4d6", metalness: 1, roughness: 0.2 }),
      forged: std({ color: "#9aa1a5", metalness: 1, roughness: 0.36 }),
      dark: std({ color: "#363c41", metalness: 0.7, roughness: 0.45 }),
      piston: std({ color: "#dfe2e2", metalness: 0.95, roughness: 0.27 }),
      rubber: std({ color: "#22262a", metalness: 0, roughness: 0.85 }),
      bore: std({ color: "#b9c0c4", metalness: 1, roughness: 0.24, side: T.DoubleSide }),
      coolant: std({ color: "#7fb8d8", metalness: 0.1, roughness: 0.3, emissiveIntensity: 0.0 }),
      exhaust: std({ color: "#8b99a4", metalness: 0.9, roughness: 0.32, emissive: "#ff5a1f", emissiveIntensity: 0 }),
      core: std({ color: "#8b99a4", metalness: 0.1, roughness: 0.8, emissive: "#ff5a1f", emissiveIntensity: 0 }),
      glass: new T.MeshPhysicalMaterial({ color: "#ffffff", metalness: 0, roughness: 0.04, transparent: true, opacity: 0.16, side: T.DoubleSide, depthWrite: false, clearcoat: 1 }),
      oil: new T.MeshPhysicalMaterial({ color: "#8b99a4", metalness: 0, roughness: 0.08, transparent: true, opacity: 0.94, clearcoat: 1 }),
    };
    this.root = new T.Group(); this.scene.add(this.root);
    this.parts = {};
    const part = name => this.parts[name] ??= (() => { const g = new T.Group(); g.userData.part = name; this.root.add(g); return g; })();
    const add = (group, geometry, material, x = 0, y = 0, z = 0, shadow = true) => {
      const mesh = new T.Mesh(geometry, material); mesh.position.set(x, y, z); mesh.castShadow = shadow; mesh.receiveShadow = shadow; group.add(mesh); return mesh;
    };
    const rod = (r, l, seg = 32) => new T.CylinderGeometry(r, r, l, seg);
    const alongX = g => g.rotateZ(Math.PI / 2), alongZ = g => g.rotateX(Math.PI / 2);
    const box = (w, h, d, r = 0.03) => new T.RoundedBoxGeometry(w, h, d, 3, r);
    const tube = (points, r, seg = 60) => new T.TubeGeometry(new T.CatmullRomCurve3(points), seg, r, 20);

    // Block: the back half, with half of each bore cut into it
    const s = new T.Shape(); s.moveTo(-2.1, 0);
    CYL.forEach(x => { s.lineTo(x - BORE - 0.01, 0); s.absarc(x, 0, BORE + 0.01, Math.PI, 0, true); });
    s.lineTo(2.1, 0); s.lineTo(2.1, 0.82); s.lineTo(-2.1, 0.82); s.closePath();
    const block = new T.ExtrudeGeometry(s, { depth: DECK - 0.62, bevelEnabled: false, curveSegments: 40 }).rotateX(-Math.PI / 2);
    const cyl = part("cylinders"), cool = part("coolant");
    add(cyl, block, m.cast, 0, 0.62, 0);
    CYL.forEach(x => add(cyl, new T.CylinderGeometry(BORE, BORE, DECK - 0.62, 40, 1, true, Math.PI / 2, Math.PI), m.bore, x, 1.31, 0));
    // Painted cut faces, with the coolant passages showing through them
    [-2, -1, 0, 1, 2].forEach(x => {
      const edge = Math.abs(x) === 2, w = edge ? 0.2 : 0.2, cx = edge ? Math.sign(x) * 2.0 : x;
      add(cyl, new T.BoxGeometry(edge ? 0.2 : 0.18, DECK - 0.62, 0.02), m.cut, cx, 1.31, 0.004);
      add(cool, box(w * 0.5, 1.02, 0.05, 0.024), m.coolant, cx, 1.38, 0.006);
    });
    // Lower crankcase: back wall and the webs that carry the crank
    add(cyl, box(4.2, 1.2, 0.1), m.cast, 0, 0.03, -0.77);
    [-2, -1, 0, 1, 2].forEach(x => { const px = Math.abs(x) === 2 ? Math.sign(x) * 2.02 : x; add(cyl, new T.BoxGeometry(0.1, 0.5, 0.72), m.cast, px, 0.37, -0.4); add(cyl, new T.BoxGeometry(0.1, 0.5, 0.012), m.cut, px, 0.37, -0.034); });

    // Head
    add(cyl, new T.BoxGeometry(4.2, 0.62, 0.82), m.cast, 0, DECK + 0.33, -0.41);
    add(cyl, new T.BoxGeometry(4.2, 0.62, 0.02), m.cut, 0, DECK + 0.33, 0.004);
    add(cyl, new T.BoxGeometry(4.24, 0.03, 0.86), m.dark, 0, DECK + 0.01, -0.41);
    [-2, -1, 0, 1, 2].forEach(x => add(cool, box(0.1, 0.36, 0.05, 0.024), m.coolant, Math.abs(x) === 2 ? Math.sign(x) * 2.0 : x, DECK + 0.32, 0.006));

    // Valves, springs, camshaft
    const lobe = new T.Shape(); lobe.absarc(0, 0, 0.12, 0, Math.PI, false); lobe.quadraticCurveTo(-0.11, -0.13, -0.045, -0.225); lobe.quadraticCurveTo(0, -0.25, 0.045, -0.225); lobe.quadraticCurveTo(0.11, -0.13, 0.12, 0);
    const lobeG = new T.ExtrudeGeometry(lobe, { depth: 0.13, bevelEnabled: true, bevelSize: 0.008, bevelThickness: 0.008, bevelSegments: 2, curveSegments: 24 }).translate(0, 0, -0.065).rotateY(Math.PI / 2);
    const helix = []; for (let i = 0; i <= 110; i++) { const a = i / 110 * Math.PI * 2 * 5.5; helix.push(V(Math.cos(a) * 0.075, i / 110 * 0.24, Math.sin(a) * 0.075)); }
    const springG = new T.TubeGeometry(new T.CatmullRomCurve3(helix), 160, 0.012, 7);
    const valveG = new T.LatheGeometry([[0, 0], [0.135, 0], [0.135, 0.018], [0.05, 0.06], [0.022, 0.14], [0.022, 0.9], [0, 0.9]].map(p => new T.Vector2(...p)), 28);
    const portIn = x => tube([V(x, DECK + 0.07, 0), V(x, DECK + 0.2, -0.01), V(x - 0.02, DECK + 0.38, -0.12), V(x - 0.02, DECK + 0.45, -0.5)], 0.095, 24);
    add(cyl, alongX(rod(0.055, 4.3)), m.steel, 0, 3.12, 0.04);
    this.valves = [];
    CYL.forEach((x, i) => [[-0.18, 450], [0.18, 270]].forEach(([dx, peak], k) => {
      add(k ? part("exhaust") : cyl, portIn(x + dx), k ? m.exhaust : m.dark, 0, 0, 0);
      const valve = add(cyl, valveG, m.steel, x + dx, DECK, 0.04), spring = add(cyl, springG, m.forged, x + dx, DECK + 0.64, 0.04);
      const cap = add(cyl, rod(0.09, 0.03), m.forged, x + dx, DECK + 0.9, 0.04), cam = add(cyl, lobeG, m.steel, x + dx, 3.12, 0.04);
      this.valves.push({ valve, spring, cap, cam, cyl: i, peak });
    }));

    // Injectors and the rail that feeds them
    const fuel = part("fuel");
    add(fuel, alongX(rod(0.062, 3.7)), m.steel, 0, 3.34, 0.36);
    [-1.85, 1.85].forEach(x => add(fuel, alongX(rod(0.085, 0.12, 6)), m.forged, x, 3.34, 0.36));
    this.sprays = CYL.map(x => {
      add(fuel, rod(0.035, 0.55), m.steel, x, DECK + 0.36, 0.13); add(fuel, rod(0.066, 0.3), m.dark, x, DECK + 0.66, 0.13); add(fuel, rod(0.045, 0.08, 6), m.steel, x, DECK + 0.84, 0.13);
      add(fuel, tube([V(x, DECK + 0.86, 0.13), V(x, 3.02, 0.17), V(x + 0.14, 3.16, 0.34), V(x + 0.14, 3.34, 0.36)], 0.02, 30), m.steel); add(fuel, alongX(rod(0.08, 0.09, 6)), m.forged, x + 0.14, 3.34, 0.36);
      const cone = add(fuel, new T.CylinderGeometry(0.01, 0.2, 0.16, 24, 1, true), new T.MeshBasicMaterial({ color: "#fff3d6", transparent: true, opacity: 0, depthWrite: false, side: T.DoubleSide }), x, DECK - 0.02, 0.05, false); return cone;
    });

    // Pistons, rods and the burning gas above them
    const pistonG = new T.LatheGeometry([[0, 0.23], [0.13, 0.17], [0.21, 0.17], [0.25, 0.28], [0.378, 0.28], [0.385, 0.27], [0.385, 0.225], [0.362, 0.225], [0.362, 0.195], [0.385, 0.195], [0.385, 0.15], [0.362, 0.15], [0.362, 0.12], [0.385, 0.12], [0.385, -0.22], [0.33, -0.22], [0.33, 0.05], [0, 0.05]].map(p => new T.Vector2(...p)), 56);
    const shank = new T.Shape(); shank.moveTo(-0.11, 0.1); shank.lineTo(-0.065, 1.16); shank.lineTo(0.065, 1.16); shank.lineTo(0.11, 0.1); shank.closePath();
    const shankG = new T.ExtrudeGeometry(shank, { depth: 0.1, bevelEnabled: true, bevelSize: 0.012, bevelThickness: 0.012, bevelSegments: 2 }).translate(0, 0, -0.05).rotateY(Math.PI / 2);
    this.cyl = CYL.map((x, i) => {
      const piston = new T.Group(); piston.position.x = x; add(piston, pistonG, m.piston); add(piston, alongX(rod(0.085, 0.62)), m.steel); cyl.add(piston);
      const con = new T.Group(); con.position.x = x; add(con, shankG, m.forged); add(con, alongX(rod(0.2, 0.17, 40)), m.forged); add(con, alongX(rod(0.13, 0.15, 32)), m.forged, 0, ROD, 0); add(con, box(0.11, 0.06, 0.46, 0.02), m.steel, 0, -0.03, 0); cyl.add(con);
      add(cyl, new T.CylinderGeometry(BORE + 0.012, BORE + 0.012, DECK - 0.62, 40, 1, true, -Math.PI / 2, Math.PI), m.glass, x, 1.31, 0, false);
      const gas = add(cyl, rod(0.376, 1, 40), new T.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }), x, 1.5, 0, false);
      const light = new T.PointLight("#ff8a3c", 0, 2.6, 1.6); light.position.set(x, DECK - 0.12, 0.3); this.root.add(light);
      return { piston, con, gas, light, fire: FIRE[i] };
    });

    // Crankshaft
    const web = new T.Shape(); web.moveTo(-0.17, THROW); web.absarc(0, THROW, 0.17, Math.PI, 0, true); web.lineTo(0.2, 0.02); web.lineTo(0.41, -0.11); web.absarc(0, 0, 0.425, -0.27, -Math.PI + 0.27, true); web.lineTo(-0.2, 0.02); web.closePath();
    const webG = new T.ExtrudeGeometry(web, { depth: 0.1, bevelEnabled: true, bevelSize: 0.014, bevelThickness: 0.014, bevelSegments: 2, curveSegments: 28 }).translate(0, 0, -0.05).rotateY(Math.PI / 2);
    this.crank = new T.Group(); cyl.add(this.crank);
    [-2.05, -1, 0, 1, 2.05].forEach(x => add(this.crank, alongX(rod(0.15, Math.abs(x) > 2 ? 0.5 : 0.34)), m.steel, x, 0, 0));
    CYL.forEach((x, i) => {
      const g = new T.Group(); g.rotation.x = -FIRE[i] * RAD; g.position.x = x; this.crank.add(g);
      add(g, webG, m.forged, -0.22, 0, 0); add(g, webG, m.forged, 0.22, 0, 0); add(g, alongX(rod(0.13, 0.36)), m.steel, 0, THROW, 0);
    });
    const fly = new T.Group(); fly.position.x = 2.5; this.crank.add(fly);
    add(fly, alongX(rod(0.95, 0.16, 90)), m.forged); add(fly, alongX(rod(0.7, 0.2, 64)), m.steel); add(fly, alongX(rod(0.26, 0.26)), m.dark);
    const teeth = new T.InstancedMesh(new T.BoxGeometry(0.1, 0.05, 0.035), m.forged, 96), o = new T.Object3D();
    for (let i = 0; i < 96; i++) { const a = i / 96 * Math.PI * 2; o.position.set(0, Math.cos(a) * 0.965, Math.sin(a) * 0.965); o.rotation.set(a, 0, 0); o.updateMatrix(); teeth.setMatrixAt(i, o.matrix); } fly.add(teeth);
    for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2; add(fly, alongX(rod(0.05, 0.24, 6)), m.dark, 0, Math.cos(a) * 0.45, Math.sin(a) * 0.45); }

    // Timing drive: the cam wheel is twice the crank wheel, so it turns at half the speed
    const gear = r => { const g = new T.Group(); add(g, alongX(rod(r, 0.16, 48)), m.forged); add(g, alongX(rod(r * 0.72, 0.18, 48)), m.dark); add(g, alongX(rod(r * 0.3, 0.22)), m.steel); for (let i = 0; i < 5; i++) { const a = i / 5 * Math.PI * 2; add(g, alongX(rod(r * 0.13, 0.19, 20)), m.steel, 0, Math.cos(a) * r * 0.52, Math.sin(a) * r * 0.52); } return g; };
    this.low = gear(0.23); this.low.position.set(-2.38, 0, 0); this.high = gear(0.46); this.high.position.set(-2.38, 3.12, 0.04); cyl.add(this.low, this.high);
    const loop = (shape, e) => { const b = Math.asin(0.23 / 3.12); shape.absarc(0, 3.12, 0.46 + e, -b, Math.PI + b, false); shape.absarc(0, 0, 0.23 + e, Math.PI + b, 2 * Math.PI - b, false); shape.closePath(); return shape; };
    const belt = loop(new T.Shape(), 0.045); belt.holes.push(loop(new T.Path(), 0.005));
    add(cyl, new T.ExtrudeGeometry(belt, { depth: 0.13, bevelEnabled: false, curveSegments: 40 }).translate(0, 0, -0.065).rotateY(Math.PI / 2), m.rubber, -2.38, 0, 0.02);

    // Alternator
    const alt = part("charging"); alt.position.set(-2.12, 1.25, 0.86);
    add(alt, alongX(rod(0.38, 0.62, 48)), m.cast); add(alt, alongX(rod(0.33, 0.7, 48)), m.dark);
    for (let i = 0; i < 18; i++) { const a = i / 18 * Math.PI * 2; add(alt, new T.BoxGeometry(0.5, 0.03, 0.05), m.steel, 0, Math.cos(a) * 0.385, Math.sin(a) * 0.385); }
    this.rotor = new T.Group(); this.rotor.position.x = -0.45; alt.add(this.rotor); add(this.rotor, alongX(rod(0.2, 0.14, 40)), m.forged);
    for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2; add(this.rotor, alongX(rod(0.035, 0.16, 12)), m.dark, 0, Math.cos(a) * 0.12, Math.sin(a) * 0.12); }
    add(alt, box(0.3, 0.16, 0.7), m.cast, 0, -0.12, -0.6);

    // Sump
    const oil = part("oil");
    add(oil, box(4.2, 0.08, 1.42), m.cast, 0, -1.34, -0.1); add(oil, box(4.2, 0.76, 0.08), m.cast, 0, -0.97, -0.78);
    [-2.06, 2.06].forEach(x => add(oil, box(0.08, 0.76, 1.42), m.cast, x, -0.97, -0.1));
    add(oil, new T.BoxGeometry(4.04, 0.7, 0.02), m.glass, 0, -0.97, 0.6, false);
    this.pool = add(oil, new T.PlaneGeometry(4.02, 1.32, 60, 12).rotateX(-Math.PI / 2), m.oil, 0, -0.9, -0.08, false);
    add(oil, new T.BoxGeometry(4.02, 0.4, 1.32), m.oil, 0, -1.105, -0.08, false);
    add(oil, box(0.5, 0.12, 0.5), m.dark, 0.9, -1.2, 0); add(oil, tube([V(0.9, -1.15, 0), V(0.9, -0.8, -0.2), V(0.9, -0.45, -0.6), V(0.9, -0.3, -0.75)], 0.05, 24), m.steel);

    // Breathing: intake above, exhaust below it, turbo on the right
    const turbo = part("turbo"), ex = part("exhaust"), C = V(3.05, 3.1, 0);
    const pressed = [V(3.05, 3.56, -0.1), V(2.55, 3.72, -0.25), V(2.15, 3.82, -0.8), V(1.95, 3.85, -1.35), V(1.55, 3.85, -1.5), V(0, 3.85, -1.5), V(-1.75, 3.85, -1.5)];
    this.airPath = new T.CatmullRomCurve3(pressed);
    add(turbo, new T.TubeGeometry(this.airPath, 120, 0.2, 28), m.glass, 0, 0, 0, false); add(turbo, new T.SphereGeometry(0.2, 28, 18), m.glass, -1.75, 3.85, -1.5, false);
    [0.12, 0.3].forEach(t => { const p = this.airPath.getPointAt(t), ring = add(turbo, new T.TorusGeometry(0.205, 0.022, 12, 40), m.steel, p.x, p.y, p.z); ring.lookAt(p.clone().add(this.airPath.getTangentAt(t))); });
    CYL.forEach(x => {
      add(turbo, tube([V(x - 0.18, 3.72, -1.5), V(x - 0.18, 3.35, -1.52), V(x - 0.18, 2.75, -1.3), V(x - 0.2, 2.45, -0.8)], 0.105, 40), m.glass, 0, 0, 0, false);
      add(turbo, alongZ(new T.CylinderGeometry(0.16, 0.16, 0.05, 32)), m.steel, x - 0.2, 2.45, -0.84);
      add(ex, tube([V(x + 0.18, 2.42, -0.8), V(x + 0.18, 2.5, -1.0), V(x + 0.2, 2.8, -1.12), V(x + 0.32, 3.08, -1.05)], 0.105, 40), m.exhaust); add(ex, alongZ(new T.CylinderGeometry(0.16, 0.16, 0.05, 32)), m.steel, x + 0.18, 2.42, -0.84);
    });
    add(ex, tube([V(-1.4, 3.08, -1.05), V(0, 3.08, -1.05), V(1.7, 3.08, -1.05), V(2.4, 2.95, -1.05), V(3.05, 2.62, -1.05)], 0.155, 90), m.exhaust); add(ex, new T.SphereGeometry(0.155, 24, 16), m.exhaust, -1.4, 3.08, -1.05);
    const volute = (z, start, turn, big, small, R) => { // a snail shell: the tube narrows as it winds in
      const pts = []; for (let i = 0; i <= 40; i++) { const a = start + turn * i / 40; pts.push(V(C.x + Math.cos(a) * R, C.y + Math.sin(a) * R, z)); }
      const curve = new T.CatmullRomCurve3(pts), g = new T.TubeGeometry(curve, 120, 1, 26), pos = g.attributes.position, p = new T.Vector3();
      for (let i = 0; i <= 120; i++) { const c = curve.getPointAt(i / 120), k = big + (small - big) * i / 120; for (let j = 0; j <= 26; j++) { const n = i * 27 + j; p.fromBufferAttribute(pos, n).sub(c).multiplyScalar(k).add(c); pos.setXYZ(n, p.x, p.y, p.z); } }
      g.computeVertexNormals(); return g;
    };
    add(ex, volute(-1.05, -Math.PI / 2, Math.PI * 1.95, 0.2, 0.09, 0.44), m.exhaust);
    add(ex, alongZ(rod(0.36, 0.3, 48)), m.exhaust, C.x, C.y, -1.08);
    add(turbo, volute(-0.1, Math.PI / 2, -Math.PI * 1.95, 0.2, 0.1, 0.46), m.piston);
    add(turbo, alongZ(rod(0.42, 0.1, 48)), m.piston, C.x, C.y, -0.24);
    add(turbo, alongZ(rod(0.2, 0.62)), m.cast, C.x, C.y, -0.6); [-0.42, -0.78].forEach(z => add(turbo, alongZ(rod(0.3, 0.05, 40)), m.steel, C.x, C.y, z));
    add(turbo, alongZ(new T.CylinderGeometry(0.34, 0.31, 0.34, 48, 1, true)), m.bore, C.x, C.y, 0.12); add(turbo, new T.TorusGeometry(0.34, 0.03, 16, 56), m.steel, C.x, C.y, 0.29);
    this.wheel = new T.Group(); this.wheel.position.set(C.x, C.y, -0.16); turbo.add(this.wheel);
    add(this.wheel, alongZ(new T.LatheGeometry([[0.29, -0.02], [0.2, 0.02], [0.1, 0.12], [0.065, 0.27], [0, 0.29]].map(p => new T.Vector2(...p)), 40)), m.steel); add(this.wheel, alongZ(rod(0.045, 0.1, 6)), m.dark, 0, 0, 0.31);
    const blade = (a0, tall) => { const pos = [], idx = [], N = 14, M = 6;
      for (let i = 0; i <= N; i++) for (let j = 0; j <= M; j++) { const v = i / N, u = j / M, hub = 0.065 + 0.2 * v * v, tip = 0.265 + 0.03 * v * v, r = hub + (tip - hub) * u, a = a0 + 1.05 * Math.pow(1 - v, 1.4), z = tall * (1 - v) + 0.02 * v; pos.push(Math.cos(a) * r, Math.sin(a) * r, z); }
      for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) { const k = i * (M + 1) + j; idx.push(k, k + 1, k + M + 1, k + 1, k + M + 2, k + M + 1); }
      const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals(); return g; };
    for (let i = 0; i < 12; i++) add(this.wheel, blade(i / 12 * Math.PI * 2, i % 2 ? 0.16 : 0.26), m.bore);

    // After the turbo: down into the soot filter, and out
    const fil = part("filter");
    add(ex, tube([V(C.x, C.y, -1.2), V(C.x + 0.05, C.y - 0.02, -1.62), V(C.x + 0.55, C.y - 0.2, -1.75), V(4.02, 2.45, -1.45), V(4.1, 2.02, -1.2)], 0.17, 60), m.exhaust);
    add(fil, new T.CylinderGeometry(0.17, 0.5, 0.36, 56, 1, true), m.bore, 4.1, 1.86, -1.2); add(fil, new T.CylinderGeometry(0.5, 0.17, 0.36, 56, 1, true), m.bore, 4.1, -0.36, -1.2);
    add(fil, new T.CylinderGeometry(0.5, 0.5, 1.86, 64, 1, true, Math.PI * 0.42, Math.PI * 1.42), m.bore, 4.1, 0.75, -1.2);
    [1.68, -0.18].forEach(y => { const t = add(fil, new T.TorusGeometry(0.505, 0.028, 12, 64), m.steel, 4.1, y, -1.2); t.rotation.x = Math.PI / 2; });
    m.core.map = honeycomb(); add(fil, rod(0.46, 1.8, 64), m.core, 4.1, 0.75, -1.2);
    add(fil, tube([V(4.1, -0.5, -1.2), V(4.12, -0.86, -1.18), V(4.5, -1.08, -1.1), V(5.6, -1.1, -1.0)], 0.16, 50), m.forged);

    // Moving air, seen through the glass
    this.intake = new T.CatmullRomCurve3([V(3.05, 3.1, 2.3), V(3.05, 3.1, 1.2), V(3.05, 3.1, 0.0)]);
    this.air = new T.InstancedMesh(new T.SphereGeometry(0.0125, 8, 6), new T.MeshBasicMaterial({ color: "#6d8291", transparent: true, opacity: 0.85 }), 340);
    this.air.frustumCulled = false; this.root.add(this.air);
    this.seeds = Array.from({ length: 340 }, (_, i) => ({ p: Math.random(), a: Math.random() * 6.283, r: Math.sqrt(Math.random()), s: 0.8 + Math.random() * 0.4, out: i < 90 }));
  }

  /* ---------- moving it ---------- */
  set(values) { for (const k in values) if (values[k] !== null) this.want[k] = values[k]; }

  frame(dt) {
    const n = this.now;
    for (const k in n) n[k] += (this.want[k] - n[k]) * Math.min(1, dt * (k === "rpm" || k === "boost" || k === "torque" ? 3.5 : 1.5));
    const running = n.rpm > 60;
    if (!this.still) { this.angle = (this.angle + n.rpm / 60 * 360 / SLOWED * dt) % 720; this.spin += (n.rpm / 900 + n.boost * 11) * 2.4 * dt; }
    this.crank.rotation.x = this.angle * RAD; this.low.rotation.x = this.angle * RAD; this.high.rotation.x = this.angle / 2 * RAD; this.rotor.rotation.x = this.angle * 2.4 * RAD; this.wheel.rotation.z = -this.spin;

    this.cyl.forEach((c, i) => {
      const ph = (this.angle - c.fire + 720) % 720, a = ph * RAD, py = Math.cos(a) * THROW, pz = Math.sin(a) * THROW, wrist = py + Math.sqrt(ROD * ROD - pz * pz);
      c.piston.position.y = wrist; c.con.position.set(CYL[i], py, pz); c.con.rotation.x = Math.atan2(-pz, wrist - py);
      const crown = wrist + 0.285, room = Math.max(0.02, DECK - 0.01 - crown), k = (ph % 180) / 180, g = c.gas.material;
      c.gas.scale.y = room; c.gas.position.y = crown + room / 2;
      let glow = 0;
      if (!running) { g.opacity = 0; }
      else if (ph < 180) { glow = Math.pow(1 - k, 1.6) * (0.55 + clamp(n.torque / 60, 0, 0.6)); g.color.set("#fff0c4").lerp(HOT, Math.min(1, k * 2.2)).lerp(TEMPER[2], Math.max(0, k * 1.6 - 0.6)); g.opacity = 0.9 - 0.45 * k; }
      else if (ph < 360) { g.color.copy(TEMPER[2]).lerp(TEMPER[0], k * 0.6); g.opacity = 0.42 * (1 - k * 0.5); }
      else if (ph < 540) { g.color.copy(TEMPER[0]); g.opacity = 0.1 + 0.12 * k; }
      else { g.color.copy(TEMPER[0]).lerp(TEMPER[1], k); g.opacity = 0.22 + 0.4 * k; }
      c.light.intensity = glow * (this.night ? 26 : 9);
      this.sprays[i].material.opacity = running && (ph > 700 || ph < 34) ? 0.75 : 0;
    });
    for (const v of this.valves) {
      const ph = (this.angle - FIRE[v.cyl] + 720) % 720, away = Math.abs(((ph - v.peak + 1080) % 720) - 360), lift = away < 105 ? Math.pow(Math.cos(away / 105 * Math.PI / 2), 2) * 0.115 : 0;
      v.valve.position.y = DECK - lift; v.cap.position.y = DECK + 0.9 - lift; v.spring.scale.y = (0.25 - lift) / 0.24; v.cam.rotation.x = (ph - v.peak) / 2 * RAD;
    }

    const m = this.mat; heat(n.coolant, SCALE.coolant, m.coolant.color); m.oil.color.lerpColors(OIL_COLD, OIL_WARM, clamp((n.oil - 15) / 75, 0, 1)); heat(n.exhaust, SCALE.exhaust, m.exhaust.color); heat(n.filter, SCALE.exhaust, m.core.color); m.coolant.emissive.copy(m.coolant.color); m.coolant.emissiveIntensity = this.night ? 0.55 : 0; m.oil.emissive.copy(m.oil.color); m.oil.emissiveIntensity = this.night ? 0.35 : 0.08;
    m.exhaust.emissiveIntensity = clamp((n.exhaust - 380) / 420, 0, 1) * 0.9; m.core.emissiveIntensity = clamp((n.filter - 420) / 300, 0, 1) * 0.8;
    if (running && !this.still) {
      const p = this.pool.geometry.attributes.position, t = performance.now() / 1000, h = Math.min(0.022, n.rpm / 90000 + 0.004);
      for (let i = 0; i < p.count; i++) p.setY(i, (Math.sin(p.getX(i) * 7 + t * 6) + Math.sin(p.getX(i) * 3.1 - t * 4 + p.getZ(i) * 5)) * h * 0.4); p.needsUpdate = true; this.pool.geometry.computeVertexNormals();
      this.root.position.y = Math.sin(t * 61) * 0.0016;
    }
    const flow = this.still ? 0 : n.rpm / 900 * (1 + n.boost) * dt, at = V(0, 0, 0), o = this.dummy ??= new T.Object3D();
    this.seeds.forEach((d, i) => {
      d.p = (d.p + flow * d.s * (d.out ? 0.34 : 0.11)) % 1; const curve = d.out ? this.intake : this.airPath; curve.getPointAt(d.p, at);
      const spread = d.out ? 0.26 + 0.5 * Math.pow(1 - d.p, 2) : 0.15, w = Math.cos(d.a) * d.r * spread, q = Math.sin(d.a) * d.r * spread;
      if (d.out) o.position.set(at.x + w, at.y + q, at.z); else { const tan = curve.getTangentAt(d.p), side = V(0, 1, 0).cross(tan).normalize(); o.position.copy(at).addScaledVector(side, w).y += q; }
      o.scale.setScalar(running ? (d.out ? Math.min(1, d.p * 3) : 1) : 0); o.updateMatrix(); this.air.setMatrixAt(i, o.matrix);
    }); this.air.instanceMatrix.needsUpdate = true;

    if (this.flight) {
      const f = this.flight; f.t = Math.min(1, f.t + dt / (this.still ? 0.001 : 1.25)); const e = f.t < 0.5 ? 4 * f.t ** 3 : 1 - Math.pow(-2 * f.t + 2, 3) / 2;
      this.camera.position.lerpVectors(f.p0, f.p1, e); this.controls.target.lerpVectors(f.t0, f.t1, e); if (f.t === 1) this.flight = null;
    }
    this.controls.update(); this.renderer.render(this.scene, this.camera);
  }

  /* ---------- looking at it ---------- */
  focus(name) {
    this.view = name; const v = VIEWS[name], far = this.wide < 1 ? 1 + (1 - this.wide) * 0.9 : 1;
    this.flight = { t: 0, p0: this.camera.position.clone(), t0: this.controls.target.clone(), t1: v.at.clone(), p1: v.at.clone().add(v.from.clone().sub(v.at).multiplyScalar(far * 0.84)) };
  }
  resize() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight; if (!w || !h) return; this.renderer.setSize(w, h, false);
    const before = this.wide; this.wide = w / h / 1.45; this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    if (before === undefined || Math.abs(before - this.wide) > 0.02) { this.focus(this.view); if (before === undefined) this.flight.t = 1; }
  }
  pin(name) { const p = VIEWS[name].pin.clone().project(this.camera); return { x: (p.x + 1) / 2 * this.canvas.clientWidth, y: (1 - p.y) / 2 * this.canvas.clientHeight }; }
  theme(name) {
    const night = name === "race", m = this.mat; this.night = night; this.renderer.toneMappingExposure = night ? 0.95 : 1.0; this.scene.environmentIntensity = night ? 0.36 : 0.95;
    m.cut.color.set(night ? "#28404f" : "#eef1f1"); m.cut.roughness = night ? 0.42 : 0.75; m.cast.color.set(night ? "#4b5a66" : "#7d868c"); this.glow.material.opacity = night ? 0.6 : 0;
    this.key.intensity = night ? 1.5 : 2.2; this.rim.intensity = night ? 5 : 1.1; this.rim.color.set(night ? "#58b4ea" : "#dfeaf2"); this.floor.material.opacity = night ? 0.45 : 0.2; this.air.material.color.set(night ? "#a9dcf7" : "#4f8fb3");
  }
  pointer() {
    const ray = new T.Raycaster(), at = new T.Vector2(); let down = null;
    const hit = e => { const b = this.canvas.getBoundingClientRect(); at.set((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2); ray.setFromCamera(at, this.camera);
      for (let o = ray.intersectObjects(Object.values(this.parts), true)[0]?.object; o; o = o.parent) if (o.userData.part) return o.userData.part; return null; };
    this.canvas.addEventListener("pointerdown", e => { down = [e.clientX, e.clientY]; });
    this.canvas.addEventListener("pointerup", e => { if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 5) { const p = hit(e); if (p) this.onPick(p); } down = null; });
    this.canvas.addEventListener("pointermove", e => { if (!e.buttons && e.pointerType === "mouse") this.canvas.style.cursor = hit(e) ? "pointer" : "grab"; });
  }
}

const HOT = new T.Color("#ff8a2b"), OIL_COLD = new T.Color("#4a2a0c"), OIL_WARM = new T.Color("#ffa51f");

function halo() {
  const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d"), r = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  r.addColorStop(0, "rgb(72 160 214 / .6)"); r.addColorStop(0.45, "rgb(40 104 150 / .25)"); r.addColorStop(1, "rgb(10 30 50 / 0)"); g.fillStyle = r; g.fillRect(0, 0, 256, 256);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; return t;
}

function honeycomb() {
  const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, 256, 256);
  g.fillStyle = "#3b3f42"; for (let y = 0; y < 16; y++) for (let x = 0; x < 16; x++) g.fillRect(x * 16 + 3, y * 16 + 3, 10, 10);
  const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = 1000; t.repeat.set(5, 3); t.anisotropy = 8; return t;
}
