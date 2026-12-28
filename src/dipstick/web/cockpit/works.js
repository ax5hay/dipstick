/* The gear train behind the rev counter: three spoked wheels on three levels, turned by the engine, and a toothed
   sector that turns the needle. Sizes are the dashboard's; the needle's axis is at the origin. */
import * as T from "../vendor/three.js";
import { bridge, gear, mesh, plate, polar, sector, spiral, TAU, turned } from "./gears.js";

const RAD = Math.PI / 180, FAR = 6.5;
export const WINDOW = 1.27, VIEW = 1.4; // radius of the opening it is seen through, and half the width of the picture

/* Metal cut on a lathe: the light lies across it in fans that stay where they are while the part turns. */
function metal(color, rough, { lathe = true, ...rest } = {}) {
  const m = new T.MeshPhysicalMaterial({ color, metalness: 1, roughness: rough, anisotropy: lathe ? 0.75 : 0, side: T.DoubleSide, ...rest });
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vO, vON, vAx, vAy, vWP;").replace("#include <project_vertex>", "#include <project_vertex>\nvO = transformed; vON = normal; vAx = normalMatrix * vec3(1.0, 0.0, 0.0); vAy = normalMatrix * vec3(0.0, 1.0, 0.0); vWP = (modelMatrix * vec4(transformed, 1.0)).xyz;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>
varying vec3 vO, vON, vAx, vAy, vWP; vec3 nearby(in vec3 d, in mat4 m) { return normalize(transformDirectionByInverseViewMatrix(d, m) + vWP * 0.22); }`)
      .replace("#include <envmap_physical_pars_fragment>", "#define transformDirectionByInverseViewMatrix nearby\n#include <envmap_physical_pars_fragment>\n#undef transformDirectionByInverseViewMatrix");
    if (lathe) s.fragmentShader = s.fragmentShader.replace("#include <lights_physical_fragment>", `#include <lights_physical_fragment>
        float flat_ = smoothstep(0.95, 0.985, abs(vON.z)), rad = max(length(vO.xy), 1e-3); vec2 along = vec2(-vO.y, vO.x) / rad;
        material.anisotropy *= flat_; material.roughness = mix(0.12, material.roughness, flat_); material.alphaT = mix(pow2(material.roughness), 1.0, pow2(material.anisotropy));
        material.anisotropyT = normalize(vAx * along.x + vAy * along.y); material.anisotropyB = normalize(cross(normal, material.anisotropyT));`);
  };
  m.customProgramCacheKey = () => `works-${lathe}`; return m;
}

/* What the metal reflects: long lamps in a dark blue room, and one warm one. */
function room(renderer) {
  const s = new T.Scene(), lamp = (w, h, x, y, z, power, tint = "#eaf4ff") => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(tint).multiplyScalar(power), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
  s.add(new T.Mesh(new T.SphereGeometry(40, 24, 16), new T.MeshBasicMaterial({ color: "#16222c", side: T.DoubleSide })));
  lamp(26, 6, 0, 17, 13, 7); lamp(4, 20, -21, 5, 13, 5, "#a9dcff"); lamp(3, 18, 22, 3, 9, 4, "#ffb27a"); lamp(34, 5, -3, 11, 21, 1.8); lamp(22, 5, 0, -17, 12, 1.6, "#7fc4f2");
  const p = new T.PMREMGenerator(renderer), t = p.fromScene(s, 0.02).texture; p.dispose(); s.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); }); return t;
}

export class Works {
  constructor(renderer) {
    const s = this.scene = new T.Scene(); this.env = s.environment = room(renderer); s.environmentIntensity = 1.5;
    this.camera = new T.PerspectiveCamera(2 * Math.atan(VIEW / FAR) / RAD, 1, 1, 12); this.camera.position.z = FAR;
    const key = this.key = new T.DirectionalLight("#f2f8ff", 4.2); key.position.set(-1.6, 3.4, 4.2); key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.bias = -0.0006; key.shadow.normalBias = 0.006; key.shadow.radius = 3; Object.assign(key.shadow.camera, { left: -1.8, right: 1.8, top: 1.8, bottom: -1.8, near: 1, far: 9 }); s.add(key);
    this.steel = metal("#dfe5ea", 0.26); this.dark = metal("#5a6875", 0.3, { lathe: false }); this.floor = metal("#2f4a5e", 0.42); this.pin = metal("#e6ebef", 0.14, { lathe: false }); this.collar = metal("#ff7a2f", 0.22, { lathe: false });
    this.turn = 0; this.build(); this.set(0, 0);
  }
  add(geometry, material, x = 0, y = 0, z = 0) { const m = new T.Mesh(geometry, material); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; this.scene.add(m); return m; }
  build() {
    const M = 0.044, A = { z: 30, p: 11, x: -0.6, y: 0.4 }, B = { z: 26, p: 11 }, C = { z: 22 };
    const beside = (o, from, z1, z2, deg) => { const d = M * (z1 + z2) / 2; o.dir = deg * RAD; o.x = from.x + d * Math.cos(o.dir); o.y = from.y + d * Math.sin(o.dir); }; beside(B, A, A.p, B.z, 14); beside(C, B, B.p, C.z, -32);
    const L = [-0.48, -0.33, -0.18], wheel = (o, level, opt) => this.add(gear(o.z, M, opt), this.steel, o.x, o.y, L[level]), pinion = (o, level) => this.add(gear(o.p, M, { depth: 0.13, spokes: 0 }), this.pin, o.x, o.y, L[level] + 0.02);
    A.w = wheel(A, 0, { spokes: 6, spoke: 0.075, rim: 0.085, hub: 0.27 }); A.q = pinion(A, 1); B.w = wheel(B, 1, { spokes: 5, spoke: 0.07, rim: 0.075, hub: 0.26 }); B.q = pinion(B, 2); C.w = wheel(C, 2, { spokes: 5, spoke: 0.06, rim: 0.065, hub: 0.15 }); this.train = { A, B, C };
    // the case: a turned floor, a wall, and the ring the dial ends at
    this.add(plate(new T.Shape().absarc(0, 0, WINDOW, 0, TAU), 0.02, 0.001, 64), this.floor, 0, 0, -0.72).castShadow = false;
    this.add(turned([[WINDOW + 0.05, 0.02], [WINDOW - 0.008, 0.02], [WINDOW - 0.03, -0.004], [WINDOW - 0.03, -0.74]], 128), this.dark);
    // bridges, each with a bearing where a wheel's axle ends
    const bearing = (x, y, z, r) => { this.add(turned([[r, -0.03], [r, 0.014], [r * 0.9, 0.026], [r * 0.6, 0.026], [r * 0.52, 0.008]], 40), this.collar, x, y, z); this.add(turned([[r * 0.52, 0.008], [r * 0.3, 0.004], [r * 0.3, 0.026], [r * 0.16, 0.04], [0.0001, 0.042]], 32), this.pin, x, y, z); };
    const arm = (deg, o, rf, rt) => { const foot = polar(WINDOW - 0.07, deg * RAD); this.add(bridge(foot, [o.x, o.y], rf, rt), this.dark, 0, 0, -0.07); bearing(o.x, o.y, -0.07, rt * 0.62); }; arm(172, A, 0.12, 0.14); arm(58, B, 0.12, 0.13); arm(2, C, 0.1, 0.115);
    // the needle's own drive
    const m = 0.036, zp = 12, zs = 52, dir = 97 * RAD, d = m * (zp + zs) / 2 - 0.1 * m, x = d * Math.cos(dir), y = d * Math.sin(dir), swing = this.add(sector(zs, m, 76 * RAD), this.steel, x, y, 0.02), hub = this.add(gear(zp, m, { depth: 0.08, spokes: 0 }), this.pin, 0, 0, 0.03);
    bearing(x, y, 0.03, 0.07); this.add(spiral(0.24, 0.42, 5), this.pin, 0, 0, -0.03); this.drive = { swing, hub, zp, zs, dir };
  }
  /* turn: how far the first wheel has gone. needle: its angle from straight up. */
  set(turn, needle) {
    const { A, B, C } = this.train, { swing, hub, zp, zs, dir } = this.drive; A.w.rotation.z = A.q.rotation.z = turn; B.w.rotation.z = B.q.rotation.z = mesh(turn, A.p, B.z, B.dir); C.w.rotation.z = mesh(B.q.rotation.z, B.p, C.z, C.dir);
    swing.rotation.z = dir + Math.PI - needle * zp / zs; hub.rotation.z = mesh(swing.rotation.z, zs, zp, dir + Math.PI);
  }
  render(renderer) { renderer.render(this.scene, this.camera); }
  dispose() { this.env.dispose(); this.key.shadow.map?.dispose(); this.scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose(); }); }
}
