// The arena: EvoBench's architecture acted out by characters, driven ONLY by the factory's real story events.
// Six zones on a ring (Understand, Invent, Build, Check, Repair, Harbor) around the plain-code manager.
// Each plane has one cute planet toy (made in code, no pictures) that stands for the helpers working there.
import * as THREE from "/static/three/three.module.min.js";

export const ZONES = [
  { id: "understand", name: "1 · Understand", color: 0x4c8dff, stages: ["map", "M1"],
    tells: "Plain code reads every file and runs click's own tests. The Reader and Planner turn that into a map of what the project does today." },
  { id: "invent", name: "2 · Invent", color: 0xb07cff, stages: ["M2"],
    tells: "Idea makers propose features. Plain code throws out copies and anything click already has upstream; the rest become task texts." },
  { id: "build", name: "3 · Build (blind)", color: 0x2fd3b0, stages: ["M3"],
    tells: "Two Writers and the Test maker work at the same time, each in a sealed room: no one sees anyone else's work." },
  { id: "check", name: "4 · Check & attack", color: 0xffb547, stages: ["M4"],
    tells: "Plain code runs both answers against the secret tests and the same try-outs. The Mistake planter plants bugs; the tests must catch every one. Outside students solve the task from its text alone." },
  { id: "repair", name: "5 · Repair", color: 0xff6b8a, stages: ["M5"],
    tells: "Fixed rules decide which part is at fault. The Fixer repairs only that part (the text or the tests), never the answer, then the task goes back to Check." },
  { id: "harbor", name: "6 · Harbor dock", color: 0x5ce1ff, stages: ["M6"],
    tells: "The task is packed in Harbor format and sealed. Harbor must give 0.0 without the answer and 1.0 with it." },
];
const STAGE_ZONE = { map: 0, M1: 0, M2: 1, M3: 2, M4: 3, M5: 4, M6: 5 };

export const CAST = {                 // one planet toy per plane; each helper of a plane is shown by that plane's toy
  explorer: { name: "Reader", zone: 0, cap: 0x5b9bff, prop: "ring" },
  inventor: { name: "Idea maker", zone: 1, cap: 0xb68cff, prop: "sprout" },
  builders: { name: "Builders", zone: 2, cap: 0x3fd9b6, prop: "pencil" },
  checkers: { name: "Checkers", zone: 3, cap: 0xffb547, prop: "magnifier" },
  fixer: { name: "Fixer", zone: 4, cap: 0xff7f9c, prop: "wrench" },
  packer: { name: "Packer", zone: 5, cap: 0x5ce1ff, prop: "flag" },
};

export function castFor(agent, stage) {
  const a = String(agent || "").split(":")[0];
  if (a === "developer" || a === "alt_developer" || a === "tester") return "builders";
  if (a === "mutator" || a === "student") return "checkers";
  if (a === "repair" || a === "escalation") return "fixer";
  if (a === "stakeholder") return "inventor";
  if (a === "reviewer") return stage === "M1" || stage === "map" ? "explorer" : "inventor";
  if (a === "reader" || a === "analyst" || a === "embedding") return "explorer";
  return null;
}

const RING = 15;
const CROWD = 3;      // more tasks than this in one zone: one 'N tasks here' sign instead of N names
const zonePos = (i) => {
  const a = -Math.PI / 2 + (i * Math.PI * 2) / ZONES.length;
  return new THREE.Vector3(Math.cos(a) * RING, 0, Math.sin(a) * RING);
};
const zoneAngle = (i) => -Math.PI / 2 + (i * Math.PI * 2) / ZONES.length;
// The k-th of n tasks in a crowded zone: a small grid (4 across) on the zone's inner side, clear of its toy and signs.
const gridSpot = (z, k, n) => {
  const ang = zoneAngle(z), side = new THREE.Vector3(-Math.sin(ang), 0, Math.cos(ang)), out = new THREE.Vector3(Math.cos(ang), 0, Math.sin(ang));
  const cols = Math.min(4, n), row = Math.floor(k / 4), col = k % 4, inRow = Math.min(cols, n - row * 4);
  return zonePos(z).addScaledVector(side, (col - (inRow - 1) / 2) * 0.95).addScaledVector(out, -3.1 - row * 0.85);
};

function label(text, { size = 34, color = "#e9f0ff", bg = "rgba(10,16,34,.78)", border = "#4c8dff" } = {}) {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  g.font = `600 ${size}px Inter, Segoe UI, system-ui, sans-serif`;
  const lines = String(text).split("\n"), w = Math.max(...lines.map((l) => g.measureText(l).width)) + size * 1.2;
  c.width = Math.ceil(w); c.height = Math.ceil(lines.length * size * 1.25 + size * 0.6);
  g.font = `600 ${size}px Inter, Segoe UI, system-ui, sans-serif`;
  g.fillStyle = bg; g.strokeStyle = border; g.lineWidth = 3;
  const r = size * 0.45; g.beginPath(); g.roundRect(2, 2, c.width - 4, c.height - 4, r); g.fill(); g.stroke();
  g.fillStyle = color; g.textBaseline = "middle";
  lines.forEach((l, i) => g.fillText(l, size * 0.6, size * 0.3 + size * 1.25 * (i + 0.5)));
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthWrite: false, transparent: true }));
  const k = 0.02; s.scale.set(c.width * k, c.height * k, 1); s.renderOrder = 10;
  return s;
}

function freeLabel(s) { s.material.map?.dispose(); s.material.dispose(); }

function glowTexture(color = "#ffffff") {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, color); grd.addColorStop(0.25, color + "aa"); grd.addColorStop(1, "transparent");
  g.fillStyle = grd; g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
const GLOW = glowTexture("#ffffff");
let MOON = null;
function glow(color, size) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOW, color, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  s.scale.setScalar(size); return s;
}
const std = (color, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.45, metalness: 0.1, ...extra });

// ------------------------------------------------------------------ the planet toys: one soft little planet with a face on each plane
function soft(color, extra = {}) { return new THREE.MeshStandardMaterial({ color, roughness: 0.92, metalness: 0, ...extra }); }
function onBody(obj, r, yaw, pitch, y0) {   // put a small part on the body's surface, facing outwards
  const d = new THREE.Vector3(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
  obj.position.copy(d.clone().multiplyScalar(r)).add(new THREE.Vector3(0, y0, 0));
  obj.lookAt(obj.position.clone().add(d)); return obj;
}
function planetSkin(def) {            // the planet's painted surface: soft colour bands and round spots (face side kept clean)
  const c = document.createElement("canvas"); c.width = 512; c.height = 256; const g = c.getContext("2d");
  const base = new THREE.Color(def.cap), hex = (k) => "#" + k.getHexString();
  const deep = base.clone().multiplyScalar(0.8), grd = g.createLinearGradient(0, 0, 0, 256);
  grd.addColorStop(0, hex(base.clone().lerp(new THREE.Color(0xffffff), 0.35)));
  grd.addColorStop(0.5, hex(base.clone().lerp(new THREE.Color(0xffffff), 0.18))); grd.addColorStop(1, hex(deep));
  g.fillStyle = grd; g.fillRect(0, 0, 512, 256);
  for (const [y, h, a] of [[70, 14, 0.16], [168, 18, 0.14], [196, 8, 0.12]]) { g.fillStyle = `rgba(255,255,255,${a})`; g.fillRect(0, y, 512, h); }
  const r = rand(def.zone * 31 + 7);
  for (let k = 0; k < 7; k++) {
    const x = r() < 0.5 ? 20 + r() * 150 : 340 + r() * 150, y = 40 + r() * 170, s = 8 + r() * 16;
    g.fillStyle = hex(deep); g.globalAlpha = 0.55; g.beginPath(); g.arc(x, y, s, 0, Math.PI * 2); g.fill();
    g.fillStyle = "#ffffff"; g.globalAlpha = 0.18; g.beginPath(); g.arc(x - s * 0.25, y - s * 0.25, s * 0.55, 0, Math.PI * 2); g.fill();
  }
  g.globalAlpha = 1;
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; return tex;
}
function toy(def) {                    // a perfectly round little planet with a face, a soft glow and a tiny moon
  const g = new THREE.Group(), R = 0.9, Y = 1.15, col = new THREE.Color(def.cap);
  const body = new THREE.Mesh(new THREE.SphereGeometry(R, 64, 48),
    new THREE.MeshStandardMaterial({ map: planetSkin(def), roughness: 0.55, metalness: 0, emissive: col, emissiveIntensity: 0.12 }));
  body.position.y = Y; body.rotation.y = -Math.PI / 2; g.add(body);
  const halo = glow(col.clone().lerp(new THREE.Color(0xffffff), 0.4), R * 3.0); halo.material.opacity = 0.35;
  halo.position.set(0, Y, -0.3); g.add(halo);
  const ink = new THREE.MeshStandardMaterial({ color: 0x15131c, roughness: 0.15, metalness: 0.1 }), shine = new THREE.MeshBasicMaterial({ color: 0xffffff });
  for (const s of [-1, 1]) {                               // big glossy eyes with a bright spot, pink cheeks
    const eye = new THREE.Mesh(new THREE.SphereGeometry(0.15, 20, 16), ink); onBody(eye, R * 0.95, s * 0.33, 0.12, Y); eye.scale.set(0.9, 1.15, 0.55); g.add(eye);
    const sp = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 8), shine); onBody(sp, R * 1.02, s * 0.33 - 0.05, 0.2, Y); g.add(sp);
    const cheek = new THREE.Mesh(new THREE.CircleGeometry(0.11, 20), new THREE.MeshBasicMaterial({ color: 0xff8fae, transparent: true, opacity: 0.75 }));
    onBody(cheek, R * 1.0, s * 0.62, -0.08, Y); g.add(cheek);
  }
  const smile = new THREE.Mesh(new THREE.TorusGeometry(0.075, 0.02, 6, 16, Math.PI), ink);
  onBody(smile, R * 0.99, 0, -0.08, Y); smile.rotateZ(Math.PI); g.add(smile);
  const moon = new THREE.Mesh(new THREE.SphereGeometry(0.13, 20, 14), soft(0xe9ecf5, { emissive: 0xffffff, emissiveIntensity: 0.15 }));
  moon.position.set(-R * 1.25, Y + R * 0.85, -0.2); g.add(moon);
  const shadow = new THREE.Mesh(new THREE.CircleGeometry(0.55, 32), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.28, depthWrite: false }));
  shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.02; shadow.scale.x = 1.2; g.add(shadow);   // floats above its shadow
  const prop = PROPS[def.prop]; if (prop) g.add(prop(R, Y));
  g.scale.setScalar(1.6); return g;
}
const PROPS = {
  ring: (R, Y) => {                                         // Reader: a Saturn ring and round glasses
    const p = new THREE.Group();
    const ring = new THREE.Mesh(new THREE.TorusGeometry(R * 1.42, 0.05, 8, 64), soft(0xffd98a, { emissive: 0xffc65c, emissiveIntensity: 0.25 }));
    ring.position.y = Y - 0.05; ring.rotation.set(Math.PI / 2 - 0.35, 0.25, 0); ring.scale.z = 0.4; p.add(ring);
    const frame = new THREE.MeshStandardMaterial({ color: 0x2a2440, roughness: 0.4 });
    for (const s of [-1, 1]) { const gl = new THREE.Mesh(new THREE.TorusGeometry(0.19, 0.025, 6, 24), frame); onBody(gl, R * 1.03, s * 0.33, 0.12, Y); p.add(gl); }
    const bridge = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.2, 6), frame); bridge.rotation.z = Math.PI / 2; bridge.position.set(0, Y + 0.11, R * 1.02); p.add(bridge);
    return p;
  },
  sprout: (R, Y) => {                                       // Idea maker: a little leaf sprout
    const p = new THREE.Group(), green = soft(0x6bd66b);
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.04, 0.3, 8), green); stem.position.y = Y + R * 0.92 + 0.12; p.add(stem);
    for (const s of [-1, 1]) { const leaf = new THREE.Mesh(new THREE.SphereGeometry(0.14, 16, 10), green); leaf.scale.set(1.5, 0.45, 0.8); leaf.position.set(s * 0.16, Y + R * 0.92 + 0.3, 0); leaf.rotation.z = s * 0.45; p.add(leaf); }
    return p;
  },
  pencil: (R, Y) => {                                       // Builders: a pencil tucked behind
    const p = new THREE.Group();
    const wood = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.9, 6), soft(0xffd447)); p.add(wood);
    const tip = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.2, 6), soft(0xf3d2a2)); tip.position.y = -0.55; p.add(tip);
    const rub = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.12, 8), soft(0xff8fae)); rub.position.y = 0.5; p.add(rub);
    p.position.set(0.62, Y + 0.65, -0.25); p.rotation.set(0.2, 0, -0.7); return p;
  },
  magnifier: (R, Y) => {                                    // Checkers: a magnifying glass held up
    const p = new THREE.Group();
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.24, 0.045, 8, 28), soft(0x3a3350)); p.add(rim);
    const lens = new THREE.Mesh(new THREE.CircleGeometry(0.22, 24), new THREE.MeshStandardMaterial({ color: 0xcfefff, transparent: true, opacity: 0.45, roughness: 0.05 })); p.add(lens);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.05, 0.42, 8), soft(0x8a5a3c)); handle.position.y = -0.45; p.add(handle);
    p.position.set(0.95, Y + 0.05, 0.45); p.rotation.set(0, -0.5, -0.35); return p;
  },
  wrench: (R, Y) => {                                       // Fixer: a small wrench
    const p = new THREE.Group(), steel = new THREE.MeshStandardMaterial({ color: 0xc9d2e3, roughness: 0.35, metalness: 0.6 });
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.6, 0.06), steel); p.add(bar);
    const head = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.05, 6, 16, Math.PI * 1.5), steel); head.position.y = 0.36; head.rotation.z = Math.PI * 0.75; p.add(head);
    p.position.set(-0.95, Y + 0.1, 0.4); p.rotation.z = 0.5; return p;
  },
  flag: (R, Y) => {                                         // Packer: a little harbour flag
    const p = new THREE.Group();
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.85, 6), soft(0xe9e4da)); pole.position.y = 0.42; p.add(pole);
    const cloth = new THREE.Mesh(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0.82, 0), new THREE.Vector3(0.38, 0.7, 0), new THREE.Vector3(0, 0.56, 0)]), soft(0x5ce1ff, { side: THREE.DoubleSide, emissive: 0x2a8fb0, emissiveIntensity: 0.3 }));
    cloth.geometry.computeVertexNormals(); p.add(cloth);
    p.position.set(0.2, Y + R * 0.88, -0.1); p.rotation.z = -0.15; return p;
  },
};

class Actor {
  constructor(id, def, scene) {
    this.id = id; this.def = def; this.state = "idle"; this.until = 0; this.calls = new Set(); this.started = 0;
    this.root = new THREE.Group(); scene.add(this.root);
    this.body = toy(def); this.root.add(this.body);
    this.halo = new THREE.Mesh(new THREE.TorusGeometry(0.75, 0.06, 8, 40), new THREE.MeshBasicMaterial({ color: def.cap, transparent: true, opacity: 0.9 }));
    this.halo.rotation.x = Math.PI / 2; this.halo.position.y = 3.55; this.halo.visible = false; this.root.add(this.halo);
    this.aura = glow(def.cap, 4.4); this.aura.position.y = 1.6; this.aura.material.opacity = 0; this.root.add(this.aura);
    this.tag = label(def.name, { size: 30, border: "#" + def.cap.toString(16).padStart(6, "0") }); this.tag.position.y = 4.4; this.root.add(this.tag);
    this.timer = null;
  }
  place(pos, face) { this.home = pos.clone(); this.root.position.copy(pos); this.root.lookAt(face.x, 0, face.z); }
  work(ref) { if (ref) this.calls.add(ref); if (this.state !== "work") this.started = performance.now(); this.state = "work"; this.until = performance.now() + (ref ? 120000 : 2500); }
  stop(ref, ok = true) {
    this.calls.delete(ref);
    if (!this.calls.size) { this.state = ok ? "happy" : "sad"; this.until = performance.now() + 1600; }
  }
  flash(kind) { this.state = kind; this.until = performance.now() + 1500; }
  update(t, dt) {
    const now = performance.now();
    if (this.state !== "idle" && now > this.until && !this.calls.size) this.state = "idle";
    const b = this.body, ph = t * 2 + this.def.zone * 1.3;
    let y = Math.sin(ph) * 0.04, rot = 0, sx = 1;
    if (this.state === "work") { y = Math.abs(Math.sin(t * 9)) * 0.12; rot = Math.sin(t * 5) * 0.12; }
    if (this.state === "happy") { y = Math.abs(Math.sin(t * 10)) * 0.55; rot = Math.sin(t * 12) * 0.25; }
    if (this.state === "sad") { rot = Math.sin(t * 30) * 0.12; sx = 0.96; }
    b.position.y += (y - b.position.y) * Math.min(1, dt * 12); b.rotation.z = rot; b.scale.x = sx;
    const busy = this.state === "work";
    this.halo.visible = busy; this.halo.rotation.z += dt * 3; this.halo.position.y = 3.55 + Math.sin(t * 4) * 0.08;
    const target = busy ? 0.55 : this.state === "happy" ? 0.8 : this.state === "sad" ? 0.35 : 0;
    this.aura.material.opacity += (target - this.aura.material.opacity) * Math.min(1, dt * 6);
    this.aura.material.color.set(this.state === "sad" ? 0xff4d5e : this.state === "happy" ? 0x5cff9d : this.def.cap);
    const secs = busy && this.calls.size ? Math.round((now - this.started) / 1000) : null;
    if (secs !== this.shown) {
      this.shown = secs;
      if (this.timer) { this.root.remove(this.timer); freeLabel(this.timer); }
      this.timer = secs === null ? null : label(`thinking ${secs}s${this.calls.size > 1 ? " · ×" + this.calls.size : ""}`, { size: 26, border: "#ffd447", color: "#ffe9a6" });
      if (this.timer) { this.timer.position.y = 5.5; this.root.add(this.timer); }
    }
  }
}

// ------------------------------------------------------------------ space: the moon, the orchestrator, comets that carry one message each
function rand(seed) { let x = seed >>> 0; return () => ((x = (x * 1664525 + 1013904223) >>> 0) / 4294967296); }

function moonTexture() {             // a bright, soft moon: light grey ground, gentle seas, faint craters
  const c = document.createElement("canvas"); c.width = 1024; c.height = 512; const g = c.getContext("2d"), r = rand(7);
  const base = g.createLinearGradient(0, 0, 0, 512); base.addColorStop(0, "#d4d8e0"); base.addColorStop(0.5, "#c2c7d1"); base.addColorStop(1, "#b0b6c2");
  g.fillStyle = base; g.fillRect(0, 0, 1024, 512);
  for (let k = 0; k < 2600; k++) { g.fillStyle = `rgba(${r() < 0.5 ? "150,156,172" : "255,255,255"},${0.04 + r() * 0.06})`; g.fillRect(r() * 1024, r() * 512, 2 + r() * 6, 2 + r() * 6); }
  for (let k = 0; k < 9; k++) { g.fillStyle = "rgba(150,158,178,.22)"; g.beginPath(); g.ellipse(r() * 1024, 80 + r() * 350, 60 + r() * 120, 30 + r() * 60, 0, 0, Math.PI * 2); g.fill(); }  // soft seas
  for (let k = 0; k < 150; k++) {                                                                                      // craters
    const x = r() * 1024, y = r() * 512, rad = 3 + Math.pow(r(), 3) * 34;
    g.fillStyle = "rgba(150,156,175,.28)"; g.beginPath(); g.arc(x, y, rad, 0, Math.PI * 2); g.fill();
    g.strokeStyle = "rgba(255,255,255,.5)"; g.lineWidth = Math.max(1, rad * 0.16); g.beginPath(); g.arc(x - rad * 0.12, y - rad * 0.12, rad, Math.PI * 0.9, Math.PI * 1.9); g.stroke();
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}

const RIM_VS = "varying vec3 vN; varying vec3 vV; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); vN = normalize(normalMatrix * normal); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }";
function rimLight(color, strength = 1.6, power = 2.4) {     // light that gathers at the moon's edge, like sunlight catching it
  return new THREE.ShaderMaterial({
    uniforms: { c: { value: new THREE.Color(color) }, s: { value: strength }, p: { value: power } }, vertexShader: RIM_VS,
    fragmentShader: "uniform vec3 c; uniform float s; uniform float p; varying vec3 vN; varying vec3 vV; void main(){ float f = pow(1.0 - max(dot(vN, vV), 0.0), p) * s; gl_FragColor = vec4(c * f, f); }",
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });
}
function atmosphere(color, inner) {   // a soft shining shell around the moon, brightest right at its edge
  return new THREE.ShaderMaterial({
    uniforms: { c: { value: new THREE.Color(color) }, k: { value: inner } }, vertexShader: RIM_VS,
    fragmentShader: "uniform vec3 c; uniform float k; varying vec3 vN; varying vec3 vV; void main(){ float f = pow(clamp(-dot(vN, vV) / k, 0.0, 1.0), 2.2); gl_FragColor = vec4(c * f, f); }",
    side: THREE.BackSide, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });
}

function lane(a, b, height) {        // a curved path through space between two points
  const mid = a.clone().lerp(b, 0.5); mid.y += height;
  return new THREE.QuadraticBezierCurve3(a.clone(), mid, b.clone());
}

class StarField {                    // short bursts of sparks (a finished package, a task at the dock)
  constructor(scene, max = 600) {
    this.max = max; this.p = [];
    this.pos = new Float32Array(max * 3); this.col = new Float32Array(max * 3);
    const geo = (this.geo = new THREE.BufferGeometry());
    geo.setAttribute("position", new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute("color", new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setDrawRange(0, 0);
    this.points = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.7, map: GLOW, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.points.frustumCulled = false; scene.add(this.points);
  }
  puff(at, n, color, power = 4) {
    const c = new THREE.Color(color);
    for (let k = 0; k < n && this.p.length < this.max; k++)
      this.p.push({ at: at.clone(), v: new THREE.Vector3(Math.random() - 0.5, Math.random() * 0.8, Math.random() - 0.5).multiplyScalar(power), c, life: 1, fade: 0.7 + Math.random() * 0.6 });
  }
  update(dt) {
    this.p = this.p.filter((s) => { s.at.addScaledVector(s.v, dt); s.v.multiplyScalar(1 - dt * 1.5); s.life -= dt * s.fade; return s.life > 0; });
    this.p.forEach((s, i) => { this.pos.set([s.at.x, s.at.y, s.at.z], i * 3); this.col.set([s.c.r * s.life, s.c.g * s.life, s.c.b * s.life], i * 3); });
    this.geo.setDrawRange(0, this.p.length);
    this.geo.attributes.position.needsUpdate = true; this.geo.attributes.color.needsUpdate = true;
  }
  clear() { this.p = []; }
}

// One message = one comet = one target. It flies on its own arc, shows a faint dotted path while it travels,
// and makes a small ripple only where it lands. Comets leave one by one, so parallel work shows as separate arcs.
export const FLOW = { send: 0xffc65c, back: 0x4fe3d0, redo: 0xff6b8a, fail: 0xff4d5e };
class Comets {
  constructor(scene, max = 48, tail = 26) {
    this.scene = scene; this.max = max; this.tail = tail; this.live = []; this.rip = []; this.next = 0; this.now = 0;
    const n = max * tail; this.pos = new Float32Array(n * 3); this.col = new Float32Array(n * 3);
    const geo = (this.geo = new THREE.BufferGeometry());
    geo.setAttribute("position", new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute("color", new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setDrawRange(0, 0);
    this.points = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.75, map: GLOW, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
    this.points.frustumCulled = false; scene.add(this.points);
  }
  // from / to: functions that return the current position, so a comet lands on a target that floats
  fly(from, to, color, { height = 4, secs = 1.5, then } = {}) {
    if (this.live.length >= this.max) { then?.(); return; }
    const wait = Math.max(0, this.next - this.now); this.next = this.now + wait + 0.22;
    const c = new THREE.Color(color);
    const head = glow(color, 1.9), spark = glow(0xffffff, 0.8); head.visible = spark.visible = false;
    this.scene.add(head); this.scene.add(spark);
    this.live.push({ from, to, c, head, spark, height, secs, then, t: -wait / secs, guide: null, landed: false });
  }
  ripple(at, color) {
    const m = new THREE.Mesh(new THREE.RingGeometry(0.82, 1, 48), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 1, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.copy(at); this.scene.add(m); this.rip.push({ m, life: 1 });
  }
  path(cm) {                          // re-aimed every frame, so the comet lands on its target even while it moves
    const a = cm.from(), b = cm.to(), mid = a.clone().lerp(b, 0.5); mid.y = Math.max(a.y, b.y) + cm.height;
    return new THREE.QuadraticBezierCurve3(a, mid, b);
  }
  update(dt) {
    this.now += dt; const tmp = new THREE.Vector3(); let i = 0;
    this.live = this.live.filter((cm) => {
      cm.t += dt / cm.secs;
      if (cm.t < 0) return true;
      const curve = this.path(cm);
      if (!cm.guide) {                 // the dotted path appears when the comet leaves
        const g = new THREE.BufferGeometry().setFromPoints(curve.getPoints(48));
        cm.guide = new THREE.Line(g, new THREE.LineDashedMaterial({ color: cm.c, dashSize: 0.35, gapSize: 0.3, transparent: true, opacity: 0, depthWrite: false }));
        cm.guide.computeLineDistances(); this.scene.add(cm.guide); cm.head.visible = cm.spark.visible = true;
      } else {                         // move the dotted path in place (no new buffers every frame)
        const a = cm.guide.geometry.attributes.position;
        curve.getPoints(48).forEach((p, k) => a.setXYZ(k, p.x, p.y, p.z)); a.needsUpdate = true;
      }
      const t = Math.min(1, cm.t), ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
      curve.getPoint(ease, tmp); cm.head.position.copy(tmp); cm.spark.position.copy(tmp);
      cm.guide.material.opacity = t < 1 ? Math.min(0.45, t * 3) : Math.max(0, 0.45 - (cm.t - 1) * 1.2);
      if (t < 1) for (let k = 0; k < this.tail && i < this.max * this.tail; k++) {   // the tail: points behind the head, fading
        const u = ease - k * 0.011; if (u < 0) break;
        curve.getPoint(u, tmp); const f = Math.pow(0.88, k);
        this.pos.set([tmp.x, tmp.y, tmp.z], i * 3); this.col.set([cm.c.r * f, cm.c.g * f, cm.c.b * f], i * 3); i++;
      }
      if (t >= 1 && !cm.landed) { cm.landed = true; cm.head.visible = cm.spark.visible = false; this.ripple(curve.getPoint(1), cm.c); cm.then?.(); }
      if (cm.t < 1.4) return true;
      this.drop(cm); return false;
    });
    this.geo.setDrawRange(0, i);
    this.geo.attributes.position.needsUpdate = true; this.geo.attributes.color.needsUpdate = true;
    this.rip = this.rip.filter((r) => {
      r.life -= dt * 1.1; r.m.scale.setScalar(0.6 + (1 - r.life) * 2.2); r.m.material.opacity = Math.max(0, r.life);
      if (r.life > 0) return true; this.scene.remove(r.m); r.m.geometry.dispose(); r.m.material.dispose(); return false;
    });
  }
  drop(cm) {
    for (const o of [cm.head, cm.spark, cm.guide]) if (o) { this.scene.remove(o); o.material.dispose(); }   // sprites share one geometry: never dispose it
    cm.guide?.geometry.dispose();
  }
  clear() { for (const cm of this.live) this.drop(cm); this.live = []; this.next = this.now; }
}

class Conductor {                    // the orchestrator: plain Python that hands out every piece of work and takes every result back
  constructor(scene, at) {
    this.at = at.clone(); this.pulse = 0; this.g = new THREE.Group(); this.g.position.copy(at); scene.add(this.g);
    this.core = new THREE.Mesh(new THREE.IcosahedronGeometry(0.85, 4), new THREE.MeshBasicMaterial({ color: 0xfff4dc }));
    this.g.add(this.core);
    this.inner = glow(0xffe3a6, 4.2); this.inner.material.opacity = 0.9; this.g.add(this.inner);
    this.outer = glow(0xffb547, 10); this.outer.material.opacity = 0.3; this.g.add(this.outer);
    this.rings = [[1.7, 0xffd27a, 0.9], [2.25, 0x9fe3ff, 0.6], [2.8, 0xffffff, 0.35]].map(([r, c, o], k) => {
      const m = new THREE.Mesh(new THREE.TorusGeometry(r, 0.035, 8, 160), new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: o, blending: THREE.AdditiveBlending, depthWrite: false }));
      m.rotation.set(Math.PI / 2 + (k - 1) * 0.5, k * 0.7, 0); this.g.add(m); return m;
    });
    this.say("waiting for work");
  }
  get pos() { return this.g.position.clone(); }
  say(text) {
    if (text === this.text) return; this.text = text;
    if (this.label) { this.g.remove(this.label); freeLabel(this.label); }
    this.label = label(`ORCHESTRATOR\n${text.length > 40 ? text.slice(0, 39) + "…" : text}`, { size: 28, border: "#ffd27a", color: "#fff1d0" });
    this.label.position.y = 4.4; this.g.add(this.label);
  }
  kick() { this.pulse = 1; }
  update(dt, t) {
    this.pulse = Math.max(0, this.pulse - dt * 1.6);
    this.g.position.y = this.at.y + Math.sin(t * 0.6) * 0.2;
    this.core.scale.setScalar(1 + this.pulse * 0.35 + Math.sin(t * 2.4) * 0.03);
    this.inner.scale.setScalar(4.2 + this.pulse * 2.5); this.outer.material.opacity = 0.25 + this.pulse * 0.35;
    this.rings.forEach((r, k) => { r.rotation.z += dt * (0.25 + k * 0.12 + this.pulse * 1.5) * (k % 2 ? -1 : 1); r.rotation.x += dt * 0.05 * (k - 1); });
  }
}

// ------------------------------------------------------------------ the arena
export class Arena {
  constructor(el, { onZone } = {}) {
    this.el = el; this.onZone = onZone; this.fx = []; this.finished = new Set(); this.docked = new Set(); this.tasks = new Map(); this.auto = true; this.focusZone = -1;
    const r = (this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" }));
    r.setPixelRatio(Math.min(2, devicePixelRatio)); r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 1.05;
    r.outputColorSpace = THREE.SRGBColorSpace; el.appendChild(r.domElement);
    r.domElement.addEventListener("webglcontextlost", (ev) => { ev.preventDefault(); this.lost = true; this.onLost?.(); });
    r.domElement.addEventListener("webglcontextrestored", () => { this.lost = false; });
    const s = (this.scene = new THREE.Scene());
    s.background = new THREE.Color(0x02030a);
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.1, 900);
    this.view = { yaw: 0.0, pitch: 0.42, dist: 62, target: new THREE.Vector3(0, 6, 0) };
    this.want = { yaw: 0.0, pitch: 0.42, dist: 62, target: new THREE.Vector3(0, 6, 0) };
    s.add(new THREE.HemisphereLight(0xbfd4ff, 0x10142a, 1.1));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(10, 25, 14); s.add(sun);
    this.build(); this.controls(); this.resize();
    new ResizeObserver(() => this.resize()).observe(el);
    this.clock = new THREE.Clock(); this.t = 0;
    r.setAnimationLoop(() => this.frame());
  }

  build() {
    const s = this.scene;
    this.space();
    // the orbit that carries tasks from zone to zone: a faint ring of stardust
    const orbit = new THREE.Mesh(new THREE.TorusGeometry(RING, 0.035, 6, 200), new THREE.MeshBasicMaterial({ color: 0x5ce1ff, transparent: true, opacity: 0.45 }));
    orbit.rotation.x = Math.PI / 2; s.add(orbit);
    this.dust = this.dustRing(RING, 900, 1.3, 0x8fc8ff); s.add(this.dust);
    // the moon in the middle: the plain-code judge (tests, rules, seals); no AI decides pass or fail
    const hub = (this.hub = new THREE.Group()); s.add(hub);
    MOON ||= moonTexture();
    const core = (this.core = new THREE.Mesh(new THREE.SphereGeometry(3.1, 96, 64),
      new THREE.MeshStandardMaterial({ map: MOON, emissiveMap: MOON, emissive: 0xffffff, emissiveIntensity: 0.38, roughness: 0.9, metalness: 0 })));
    core.position.y = 3.2; hub.add(core);
    const rim = new THREE.Mesh(new THREE.SphereGeometry(3.12, 96, 64), rimLight(0xcfe4ff, 0.75, 2.6)); rim.position.y = 3.2; hub.add(rim);
    const shell = new THREE.Mesh(new THREE.SphereGeometry(4.3, 96, 64), atmosphere(0x4f78b0, 0.68)); shell.position.y = 3.2; hub.add(shell);
    const moonLight = new THREE.PointLight(0xe8f0ff, 45, 50); moonLight.position.set(0, 3.2, 0); hub.add(moonLight);
    const hg = glow(0xf2f8ff, 11); hg.position.y = 3.2; hg.material.opacity = 0.22; hub.add(hg);
    const hg2 = glow(0x8cc4ff, 26); hg2.position.y = 3.2; hg2.material.opacity = 0.12; hub.add(hg2); this.moonGlow = hg;
    this.rings = [];
    const hl = label("Judge · plain code\nno AI decides pass or fail", { size: 28, border: "#bfe0ff" }); hl.position.set(0, 7.3, 0); hub.add(hl);
    // the orchestrator floats above the moon: every piece of work starts and ends here
    this.conductor = new Conductor(s, new THREE.Vector3(0, 13.5, 0));
    const tether = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 7, 8), new THREE.MeshBasicMaterial({ color: 0xffd27a, transparent: true, opacity: 0.3, blending: THREE.AdditiveBlending, depthWrite: false }));
    tether.position.y = 9.8; s.add(tether);
    // comets: one message each, from the orchestrator to one helper or back; sparks for finished packages
    this.comets = new Comets(s);
    this.stars = new StarField(s);
    // zones
    this.zones = ZONES.map((z, i) => this.zone(z, i));
    // characters
    this.actors = {};
    const slots = { explorer: [-2.4, 0.4], inventor: [-2.4, 1.0], builders: [0, -0.3], checkers: [2.7, 1.3], fixer: [-1.5, 1.6], packer: [2.6, 0.2] };
    for (const [id, def] of Object.entries(CAST)) {
      const a = (this.actors[id] = new Actor(id, def, s));
      const zp = zonePos(def.zone), ang = zoneAngle(def.zone), [dx, dz] = slots[id];
      const side = new THREE.Vector3(-Math.sin(ang), 0, Math.cos(ang)), out = new THREE.Vector3(Math.cos(ang), 0, Math.sin(ang));
      a.place(zp.clone().addScaledVector(side, dx).addScaledVector(out, dz), zp.clone().multiplyScalar(3));   // toys face outwards, towards the camera
    }
    this.raycaster = new THREE.Raycaster();
  }

  space() {                          // deep space filled with stars in four depths; the bright ones twinkle
    const s = this.scene, r = rand(42);
    const bg = document.createElement("canvas"); bg.width = bg.height = 512; const bgc = bg.getContext("2d");
    const grd = bgc.createRadialGradient(256, 230, 0, 256, 256, 380); grd.addColorStop(0, "#0b1433"); grd.addColorStop(0.55, "#050a1c"); grd.addColorStop(1, "#02030a");
    bgc.fillStyle = grd; bgc.fillRect(0, 0, 512, 512);
    s.background = new THREE.CanvasTexture(bg); s.background.colorSpace = THREE.SRGBColorSpace;
    const TINTS = [[1, 1, 1], [1, 1, 1], [0.72, 0.82, 1], [0.62, 0.74, 1], [1, 0.88, 0.68], [1, 0.78, 0.72]];
    this.sky = [0, 1, 2, 3].map((layer) => {   // a universe full of stars: thousands of faint ones, fewer big bright ones
      const n = [14000, 5200, 1300, 240][layer], pos = new Float32Array(n * 3), col = new Float32Array(n * 3);
      for (let k = 0; k < n; k++) {
        const u = r() * Math.PI * 2, v = Math.acos(2 * r() - 1), d = 260 + r() * 300;
        pos.set([Math.sin(v) * Math.cos(u) * d, Math.cos(v) * d, Math.sin(v) * Math.sin(u) * d], k * 3);
        const c = TINTS[(r() * TINTS.length) | 0], b = 0.35 + r() * 0.65; col.set([c[0] * b, c[1] * b, c[2] * b], k * 3);
      }
      const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
      const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size: [1.3, 2.1, 3.2, 4.8][layer], map: GLOW, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
      s.add(pts); return pts;
    });
  }
  dustRing(radius, n, spread, color) {
    const pos = new Float32Array(n * 3), r = rand(9);
    for (let k = 0; k < n; k++) { const a = r() * Math.PI * 2, d = radius + (r() - 0.5) * spread * 2; pos.set([Math.cos(a) * d, (r() - 0.5) * spread * 0.5, Math.sin(a) * d], k * 3); }
    const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    return new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.22, map: GLOW, color, transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending }));
  }

  zone(z, i) {
    const s = this.scene, g = new THREE.Group(), p = zonePos(i), ang = zoneAngle(i);
    g.position.copy(p); s.add(g);
    // each part of the factory is a small floating world: rock below, glowing edge above
    const rock = new THREE.Mesh(new THREE.ConeGeometry(6.3, 4.2, 6, 1), std(0x1a1d2e, { roughness: 1, flatShading: true }));
    rock.rotation.x = Math.PI; rock.position.y = -2.05; g.add(rock);
    const under = glow(z.color, 9); under.position.y = -3.5; under.material.opacity = 0.35; g.add(under);
    const pad = new THREE.Mesh(new THREE.CylinderGeometry(6.2, 6.6, 0.5, 6), std(0x121b3f, { metalness: 0.4, roughness: 0.5 }));
    pad.position.y = 0.25; pad.userData.zone = i; g.add(pad);
    const rim = new THREE.Mesh(new THREE.TorusGeometry(6.3, 0.07, 6, 6), new THREE.MeshBasicMaterial({ color: z.color, transparent: true, opacity: 0.8 }));
    rim.rotation.x = Math.PI / 2; rim.rotation.z = Math.PI / 6; rim.position.y = 0.52; g.add(rim);
    const halo = glow(z.color, 15); halo.position.y = 0.6; halo.material.opacity = 0.0; g.add(halo);
    const name = label(z.name, { size: 40, border: "#" + z.color.toString(16).padStart(6, "0") });
    const outward = new THREE.Vector3(Math.cos(ang), 0, Math.sin(ang));
    name.position.copy(outward.clone().multiplyScalar(5.2)).setY(6.2); g.add(name);
    const zoneObj = { i, z, g, pad, rim, halo, heat: 0, bad: 0, props: {} };
    const local = (dx, dz) => { const side = new THREE.Vector3(-Math.sin(ang), 0, Math.cos(ang)); return side.multiplyScalar(dx).addScaledVector(outward, dz).setY(0.5); };
    const P = zoneObj.props;
    if (z.id === "understand") {           // a city made of the project's code
      P.city = [];
      for (let k = 0; k < 16; k++) {
        const h = 0.6 + ((k * 7919) % 13) / 4, b = new THREE.Mesh(new THREE.BoxGeometry(0.75, h, 0.75), std(0x1a2a66, { emissive: 0x4c8dff, emissiveIntensity: 0.15 }));
        b.position.copy(local(0.6 + (k % 4) * 1.0, -1.8 + Math.floor(k / 4) * 1.0)).setY(0.5 + h / 2); g.add(b); P.city.push(b);
      }
    } else if (z.id === "invent") {       // the gate: new ideas pass, copies bounce off
      P.gate = new THREE.Group(); P.gate.position.copy(local(1.8, -0.6)); g.add(P.gate);
      for (const x of [-1.3, 1.3]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.18, 3, 12), std(0x2a1d55, { emissive: 0xb07cff, emissiveIntensity: 0.6 })); c.position.set(x, 1.5, 0); P.gate.add(c); }
      const bar = new THREE.Mesh(new THREE.TorusGeometry(1.3, 0.12, 8, 30, Math.PI), std(0x2a1d55, { emissive: 0xb07cff, emissiveIntensity: 0.9 })); bar.position.y = 3; P.gate.add(bar);
      P.gate.lookAt(g.position.clone().multiplyScalar(-1).add(g.position.clone().multiplyScalar(2)));
    } else if (z.id === "build") {        // three sealed glass rooms
      P.domes = [[-3.2, 0.9], [0, 2.4], [3.2, 0.9]].map(([dx, dz]) => {
        const d = new THREE.Mesh(new THREE.SphereGeometry(1.55, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x9ff7e6, transparent: true, opacity: 0.14, roughness: 0.1, metalness: 0.2, side: THREE.DoubleSide, depthWrite: false }));
        d.position.copy(local(dx, dz)).setY(0.5); g.add(d);
        const ring = new THREE.Mesh(new THREE.TorusGeometry(1.55, 0.05, 6, 48), new THREE.MeshBasicMaterial({ color: 0x2fd3b0 })); ring.rotation.x = Math.PI / 2; ring.position.copy(d.position); g.add(ring);
        return d;
      });
      const sign = label("sealed: no one sees the others' work", { size: 24, border: "#2fd3b0" }); sign.position.copy(local(0, -2.2)).setY(1.4); g.add(sign);
    } else if (z.id === "check") {        // two answers face the same try-outs; tests guard against planted mistakes
      P.peds = [-1.4, 1.4].map((dx, k) => {
        const p2 = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.75, 1.2, 16), std(0x2b2410, { emissive: 0xffb547, emissiveIntensity: 0.3 }));
        p2.position.copy(local(dx - 1.2, -0.6)).setY(1.1); g.add(p2);
        const t = label(k ? "answer 2" : "answer 1", { size: 22, border: "#ffb547" }); t.position.copy(p2.position).setY(2.3); g.add(t);
        return p2;
      });
      P.beam = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 2.8, 8), new THREE.MeshBasicMaterial({ color: 0xffd447, transparent: true, opacity: 0 }));
      P.beam.position.copy(P.peds[0].position.clone().lerp(P.peds[1].position, 0.5)).setY(1.9);
      P.beam.lookAt(P.peds[1].position.clone().setY(1.9)); P.beam.rotateX(Math.PI / 2); g.add(P.beam);
      P.shield = new THREE.Mesh(new THREE.SphereGeometry(1.4, 24, 16), new THREE.MeshBasicMaterial({ color: 0xffb547, transparent: true, opacity: 0.0, wireframe: true }));
      P.shield.position.copy(local(1.6, -1.4)).setY(1.4); g.add(P.shield);
      const tower = new THREE.Mesh(new THREE.OctahedronGeometry(0.6), std(0x3a2a00, { emissive: 0xffb547, emissiveIntensity: 0.8, flatShading: true }));
      tower.position.copy(P.shield.position); g.add(tower); P.tower = tower;
      const tt = label("secret tests", { size: 22, border: "#ffb547" }); tt.position.copy(tower.position).setY(2.9); g.add(tt);
    } else if (z.id === "repair") {
      P.wrench = new THREE.Mesh(new THREE.TorusGeometry(0.5, 0.15, 8, 20, Math.PI * 1.6), std(0x401020, { emissive: 0xff6b8a, emissiveIntensity: 0.7 }));
      P.wrench.position.copy(local(1.6, 0.2)).setY(2); g.add(P.wrench);
      const back = label("back to Check ↺", { size: 24, border: "#ff6b8a" }); back.position.copy(local(1.2, -2.2)).setY(1.2); g.add(back);
    } else if (z.id === "harbor") {
      const dock = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.25, 6), std(0x3a2a1a, { roughness: 0.8 }));
      dock.position.copy(local(0, 1.2)).setY(0.62); dock.lookAt(g.position.clone().multiplyScalar(2).setY(0.62)); g.add(dock);
      const water = new THREE.Mesh(new THREE.CircleGeometry(3.4, 32), new THREE.MeshStandardMaterial({ color: 0x0a3a6a, emissive: 0x0a4fa0, emissiveIntensity: 0.4, transparent: true, opacity: 0.85 }));
      water.rotation.x = -Math.PI / 2; water.position.copy(local(0, 3.6)).setY(0.53); g.add(water);
      P.screen = label("Harbor: no answer → 0.0\nwith our answer → 1.0", { size: 24, border: "#5ce1ff" }); P.screen.position.copy(local(-3.4, 3.4)).setY(1.1); g.add(P.screen);   // over the water, clear of the toy and the crates
      P.dock = dock;
    }
    // Small explanation signs ("answer 1", "secret tests", "Harbor: no answer -> 0.0" ...) show only when this zone is
    // looked at (picked, or under the mouse); in the overview only the zone names show, so labels never pile up.
    zoneObj.notes = g.children.filter((o) => o.isSprite && o.renderOrder === 10 && o !== name);
    zoneObj.name = name;
    return zoneObj;
  }

  controls() {
    const el = this.renderer.domElement; let drag = null, moved = 0;
    el.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY }; moved = 0; el.setPointerCapture(e.pointerId); });
    el.addEventListener("pointermove", (e) => {
      if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; moved += Math.abs(dx) + Math.abs(dy);
      drag = { x: e.clientX, y: e.clientY }; this.auto = false; this.onAuto?.(false);
      this.want.yaw -= dx * 0.006; this.want.pitch = Math.min(1.35, Math.max(0.25, this.want.pitch + dy * 0.004));
    });
    el.addEventListener("pointerup", (e) => { drag = null; if (moved < 6) this.pick(e); });
    let hoverAsk = 0;
    el.addEventListener("pointermove", (e) => {           // which zone is under the mouse (its signs then show)
      if (drag || performance.now() - hoverAsk < 80) return; hoverAsk = performance.now();
      const r = el.getBoundingClientRect();
      const m = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
      this.raycaster.setFromCamera(m, this.camera);
      const hit = this.raycaster.intersectObjects(this.zones.map((z) => z.pad))[0];
      this.hoverZone = hit ? hit.object.userData.zone : -1; el.style.cursor = hit ? "pointer" : "";
    });
    el.addEventListener("pointerleave", () => (this.hoverZone = -1));
    el.addEventListener("wheel", (e) => { e.preventDefault(); this.want.dist = Math.min(80, Math.max(12, this.want.dist * (1 + Math.sign(e.deltaY) * 0.08))); }, { passive: false });
  }
  pick(e) {
    const r = this.renderer.domElement.getBoundingClientRect();
    const m = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.raycaster.setFromCamera(m, this.camera);
    const hit = this.raycaster.intersectObjects(this.zones.map((z) => z.pad))[0];
    if (hit) { this.focus(hit.object.userData.zone, true); this.onZone?.(hit.object.userData.zone); }
    else { this.overview(); this.onZone?.(-1); }
  }
  focus(i, byHand = false) {
    if (byHand) { this.auto = false; this.onAuto?.(false); }
    this.focusZone = i; const p = zonePos(i);
    this.want.target.copy(p).setY(1.5); this.want.dist = 30; this.want.pitch = 0.5;
    this.want.yaw = Math.atan2(p.x, p.z);
  }
  overview() { this.focusZone = -1; this.want.target.set(0, 6, 0); this.want.dist = 62; this.want.pitch = 0.42; }
  spotlight(id) {                  // legend: one helper stands out, the others fade (null: all as normal)
    this.spotId = id && CAST[id] ? id : null;
    for (const [k, a] of Object.entries(this.actors)) {
      const on = !this.spotId || k === this.spotId;
      a.tag.material.opacity = on ? 1 : 0.3;
      a.root.traverse((o) => { if (o.material && o !== a.tag && o !== a.aura) { o.material.transparent = true; o.material.opacity = on ? (o.userData.op ?? (o.userData.op = o.material.opacity)) : 0.25; } });
    }
    if (this.spotId) this.actors[this.spotId].flash("happy");
  }
  onlyComets(color) { this.cometOnly = color ?? null; }    // legend: show only one kind of message (null: all)
  setAuto(on) { this.auto = on; if (on && this.focusZone < 0) this.overview(); }

  resize() {
    const w = this.el.clientWidth || 1, h = this.el.clientHeight || 1;
    this.renderer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
  }

  // ---------------------------------------------------------------- reacting to the story
  heat(i, bad = false) { const z = this.zones[i]; if (!z) return; z.heat = 1; if (bad) z.bad = 1; }
  orbs(i, n, bounce) {
    const z = this.zones[i], gate = z.props.gate; if (!gate) return;
    const start = z.g.position.clone().setY(3.5).add(new THREE.Vector3(0, 0, 0));
    const at = gate.getWorldPosition(new THREE.Vector3()).setY(1.6);
    for (let k = 0; k < Math.min(n, 14); k++) {
      const bad = k < bounce, o = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), new THREE.MeshBasicMaterial({ color: bad ? 0xff5470 : 0x6dffb0 }));
      const from = start.clone().add(new THREE.Vector3((Math.random() - 0.5) * 4, Math.random() * 2, (Math.random() - 0.5) * 4));
      o.position.copy(from); this.scene.add(o);
      this.fx.push({ m: o, life: 2.4 + k * 0.12, max: 2.4 + k * 0.12, kind: "orb", from, at, bad, delay: k * 0.12 });
    }
  }
  capsule(task) {
    let c = this.tasks.get(task); if (c) return c;
    let h = 0; for (const ch of task) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    const color = new THREE.Color().setHSL((h % 360) / 360, 0.8, 0.6);
    const m = new THREE.Mesh(new THREE.CapsuleGeometry(0.35, 0.7, 6, 12), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 0.9 }));
    const g = new THREE.Group(); g.add(m); const gl = glow(color, 2.4); g.add(gl);
    const short = task.replace(/-/g, " ").slice(0, 26);
    const tg = label(short, { size: 22, border: "#" + color.getHexString() }); tg.position.y = 1.2; g.add(tg);
    g.position.copy(zonePos(1)).setY(1.1); this.scene.add(g);
    c = { key: task, g, m, tg, zone: 1, angle: zoneAngle(1), wantAngle: zoneAngle(1), slot: this.tasks.size, state: "", color };
    this.tasks.set(task, c); return c;
  }
  // where comets start and land
  orch() { return this.conductor.pos.add(new THREE.Vector3(0, -0.4, 0)); }
  spot(actor) { return actor.root.position.clone().setY(3.0); }
  zoneSpot(i) { return zonePos(i).setY(1.4); }
  // one message: orchestrator -> one place (gold), or one place -> orchestrator (teal)
  shown(color) { return this.cometOnly == null || color === this.cometOnly; }
  sendTo(to, color = FLOW.send, then) {
    this.conductor.kick();
    if (!this.shown(color)) { setTimeout(() => then?.(), 1400); return; }      // filtered out: the work still goes on
    this.comets.fly(() => this.orch(), to, color, { height: 3.5, secs: 1.4, then });
  }
  backFrom(from, color = FLOW.back, then) {
    const done = () => { this.conductor.kick(); then?.(); };
    if (!this.shown(color)) { setTimeout(done, 1300); return; }
    this.comets.fly(from, () => this.orch(), color, { height: 3.5, secs: 1.3, then: done });
  }
  moveTask(task, zi) {
    const c = this.capsule(task); if (c.zone === zi) return c;
    const step = (Math.PI * 2) / ZONES.length, from = c.zone, back = zi < from;   // Repair -> Check steps back one zone
    // the task goes through the orchestrator: its station hands it back, the orchestrator sends it on
    this.backFrom(() => this.zoneSpot(from), FLOW.back, () => this.sendTo(() => this.zoneSpot(zi), back ? FLOW.redo : FLOW.send));
    c.wantAngle = c.wantAngle + (zi - c.zone) * step; c.zone = zi; return c;
  }
  crowdSign(z, n) {
    this.crowds = this.crowds || {};
    const have = this.crowds[z];
    if ((have?.n || 0) === n) return;
    if (have) { this.scene.remove(have.s); freeLabel(have.s); delete this.crowds[z]; }
    if (!n) return;
    const s = label(`${n} tasks here`, { size: 22, border: "#" + ZONES[z].color.toString(16).padStart(6, "0") });
    const inward = new THREE.Vector3(Math.cos(zoneAngle(z)), 0, Math.sin(zoneAngle(z))).multiplyScalar(-1.4);
    s.position.copy(gridSpot(z, 0, 1)).add(inward).setY(2.0); this.scene.add(s);     // low, just behind the crates
    this.crowds[z] = { n, s };
  }
  setTaskState(task, state) { const c = this.capsule(task); c.state = state; }
  highlight(task) { for (const [k, c] of this.tasks) c.tg.material.opacity = !task || k === task ? 1 : 0.25; this.picked = task; }

  handle(e) {
    const stage = e.stage || "", zi = STAGE_ZONE[stage], who = castFor(e.agent, stage), text = e.text || "";
    const actor = who ? this.actors[who] : null, task = e.task ? " · " + e.task.replace(/-/g, " ") : "";
    if (zi !== undefined) this.heat(zi, e.kind === "problem");
    if (e.kind === "step" && zi !== undefined) {           // a new stage starts: the orchestrator opens that station
      this.conductor.say(`opens ${ZONES[zi].name.replace(/^\d · /, "")}${task}`);
      if (!e.task) this.sendTo(() => this.zoneSpot(zi));
      if (this.auto) this.focus(zi);
    }
    if (e.kind === "ai") {                                  // work handed to one AI helper, and its answer coming back
      const ref = e.ref || text, started = /^AI call started/.test(text), done = /^AI call done/.test(text), failed = /^AI call failed/.test(text);
      const pair = [actor];
      if (actor && started) {
        this.conductor.say(`→ ${CAST[who].name}${task}`);
        this.finished.delete(ref);
        for (const a of pair) this.sendTo(() => this.spot(a), FLOW.send, () => { if (!this.finished.has(ref)) a.work(ref); });
      }
      if (actor && (done || failed)) {
        this.finished.add(ref);
        for (const a of pair) { a.stop(ref, !failed); this.backFrom(() => this.spot(a), failed ? FLOW.fail : FLOW.back); }
        this.conductor.say(`${failed ? "no answer from" : "answer from"} ${CAST[who].name}${task}`);
      }
    } else if (actor && ["doing", "think", "tool"].includes(e.kind)) actor.work();
    if (e.kind === "tool" && who === "explorer") this.lightCity(1);
    if (e.kind === "problem" && actor) actor.flash("sad");
    if ((e.kind === "decide" || e.kind === "found") && actor && /accepted|passes every check|answer ready/.test(text)) actor.flash("happy");
    // ideas at the gate (inside one station: no orchestrator traffic)
    let m = /(\d+) ideas; (\d+) repeat/.exec(text);
    if (m) this.orbs(1, +m[1], +m[2]);
    else if ((m = /(\d+) missing feature\(s\); (\d+) dropped/.exec(text))) this.orbs(1, +m[1] + +m[2], +m[2]);
    if (stage === "M2" && /task text written|spec accepted/.test(text) && e.task) { this.orbs(1, 1, 0); this.capsule(e.task); }
    // a task moves on to the next station
    if (e.task && zi !== undefined && zi >= 2) this.moveTask(e.task, zi);
    if (stage === "M4") {
      const P = this.zones[3].props;
      if (/probes:|try-outs|inputs give the same/.test(text)) P.beam.material.opacity = 1;
      if (/hidden tests pass/.test(text)) { const k = /alt_developer/.test(text) ? 1 : 0; P.peds[k].material.emissiveIntensity = 1.6; setTimeout(() => (P.peds[k].material.emissiveIntensity = 0.3), 1500); }
      if (/planted|mutant|mistake|cheat/i.test(text)) { P.shield.material.opacity = 0.75; this.actors.checkers.work(); }
      if (/verdict: strong/.test(text) && e.task) this.setTaskState(e.task, "good");
      if (/verdict: evolve/.test(text) && e.task) this.setTaskState(e.task, "fix");
      if (/verdict: rejected/.test(text) && e.task) this.setTaskState(e.task, "bad");
    }
    if (/harbor nop|written and sealed|task finished: packed|sealed/.test(text) && e.task && !this.docked.has(e.task)) {
      this.docked.add(e.task); this.moveTask(e.task, 5); this.setTaskState(e.task, "done"); setTimeout(() => this.actors.packer.flash("happy"), 2800);
      this.conductor.say(`packs${task}`);
      setTimeout(() => this.burst(zonePos(5).setY(2), 0x5ce1ff), 2800);
    }
    if (/task finished: discarded/.test(text) && e.task) this.setTaskState(e.task, "bad");
    if ((stage === "map" || stage === "M1") && e.kind === "found") {   // reading the project: what was learned flows back to the orchestrator
      this.lightCity(3);
      const now = performance.now();
      if (now - (this.lastFound || 0) > 700) { this.lastFound = now; this.backFrom(() => this.zoneSpot(0)); }
      const n = /(\d[\d,]*) (pieces of code|requirements|tests|features|functions)/.exec(text);
      this.conductor.say(n ? `learned · ${n[1]} ${n[2]}` : "reading the project");
    }
    if (e.kind === "done") { this.conductor.kick(); if (!e.task) { this.conductor.say("run finished"); if (this.auto) this.overview(); } }
    if (e.kind === "decide") this.core.material.emissiveIntensity = 0.7;      // the judge rules: the moon shines
  }
  lightCity(n) {
    const city = this.zones[0].props.city;
    for (let k = 0; k < n; k++) { const b = city[(Math.random() * city.length) | 0]; b.material.emissiveIntensity = 1.4; setTimeout(() => (b.material.emissiveIntensity = 0.15), 900); }
  }
  burst(at, color) { this.stars.puff(at, 60, color, 7); this.stars.puff(at, 30, 0xffffff, 4); }
  reset() {
    for (const c of this.tasks.values()) { this.scene.remove(c.g); freeLabel(c.tg); }
    for (const z of Object.keys(this.crowds || {})) this.crowdSign(+z, 0);
    this.tasks.clear(); this.stars.clear(); this.comets.clear(); this.finished.clear(); this.docked.clear();
    this.conductor.say("waiting for work");
    for (const a of Object.values(this.actors)) { a.calls.clear(); a.state = "idle"; }
  }

  // ---------------------------------------------------------------- every frame
  frame() {
    const dt = Math.min(0.05, this.clock.getDelta()); this.t += dt; const t = this.t;
    if (this.auto && this.focusZone < 0) this.want.yaw += dt * 0.05;
    const v = this.view, w = this.want, k = Math.min(1, dt * 3);
    let dy = w.yaw - v.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); v.yaw += dy * k;
    v.pitch += (w.pitch - v.pitch) * k; v.dist += (w.dist - v.dist) * k; v.target.lerp(w.target, k);
    this.camera.position.set(v.target.x + Math.sin(v.yaw) * Math.cos(v.pitch) * v.dist, v.target.y + Math.sin(v.pitch) * v.dist, v.target.z + Math.cos(v.yaw) * Math.cos(v.pitch) * v.dist);
    this.camera.lookAt(v.target.x, v.target.y + 0.5, v.target.z);
    this.core.rotation.y += dt * 0.08;
    this.core.material.emissiveIntensity += (0.38 - this.core.material.emissiveIntensity) * dt * 1.5;
    this.moonGlow.material.opacity = 0.2 + Math.sin(t * 1.3) * 0.04;
    this.dust.rotation.y += dt * 0.02; this.sky[0].rotation.y += dt * 0.003; this.sky[1].rotation.y -= dt * 0.002;
    this.sky[3].material.opacity = 0.65 + Math.sin(t * 1.7) * 0.35; this.sky[2].material.opacity = 0.8 + Math.sin(t * 1.1 + 2) * 0.2;   // the bright stars twinkle
    this.stars.update(dt); this.comets.update(dt); this.conductor.update(dt, t);
    for (const z of this.zones) {
      z.heat = Math.max(0, z.heat - dt * 0.18); z.bad = Math.max(0, z.bad - dt * 0.5);
      z.halo.material.opacity = 0.08 + z.heat * 0.5; z.halo.material.color.set(z.bad > 0.05 ? 0xff4d5e : z.z.color);
      z.rim.material.opacity = 0.5 + z.heat * 0.5 + Math.sin(t * 3 + z.i) * 0.1 * z.heat;
      const P = z.props;
      if (P.beam) P.beam.material.opacity = Math.max(0, P.beam.material.opacity - dt * 0.6);
      if (P.shield) { P.shield.material.opacity = Math.max(0, P.shield.material.opacity - dt * 0.35); P.shield.rotation.y += dt; P.tower.rotation.y += dt * 1.5; }
      if (P.wrench) P.wrench.rotation.z = Math.sin(t * (this.actors.fixer.state === "work" ? 10 : 1.5)) * 0.6;
      if (P.domes) P.domes.forEach((d, i) => { const a = this.actors.builders; d.material.opacity += ((a.state === "work" ? 0.28 : 0.12) - d.material.opacity) * dt * 4; });
      const looked = this.focusZone === z.i || this.hoverZone === z.i;
      for (const n of z.notes) n.visible = looked;
      z.name.material.opacity = this.spotId && CAST[this.spotId].zone !== z.i ? 0.35 : 1;
      z.name.visible = this.focusZone !== z.i;       // close up, the info box names the zone; the big name would cover its signs
    }
    for (const a of Object.values(this.actors)) a.update(t, dt);
    // tasks travel along the track and stand SIDE BY SIDE along it when several share a zone (never stacked).
    // More than CROWD tasks in one zone: their names hide and one sign says how many are there (a picked task keeps
    // its name), so labels never pile on top of each other.
    const byZone = {};
    for (const c of this.tasks.values()) (byZone[c.zone] = byZone[c.zone] || []).push(c);
    for (let z = 0; z < ZONES.length; z++) this.crowdSign(z, (byZone[z]?.length || 0) > CROWD ? byZone[z].length : 0);
    for (const list of Object.values(byZone)) list.forEach((c, k) => {
      c.angle += (c.wantAngle - c.angle) * Math.min(1, dt * 1.2);
      const n = k + 1, crowd = list.length > CROWD, lift = c.state === "done" ? 0.9 : 1.1;
      let a = c.angle;
      if (crowd && Math.abs(c.wantAngle - c.angle) < 0.05) {      // arrived: a place in the zone's grid
        const at = gridSpot(c.zone, k, list.length);
        c.g.position.lerp(at.setY(lift + Math.sin(t * 2 + n) * 0.06), Math.min(1, dt * 4));
        a = zoneAngle(c.zone);
      } else {                                                     // on the way, or few tasks: along the track
        const gap = list.length > 1 ? Math.min(0.14, 0.75 / (list.length - 1)) : 0;
        a = c.angle + (crowd ? 0 : (k - (list.length - 1) / 2) * gap);
        const r = RING - 0.6;
        c.g.position.set(Math.cos(a) * r, lift + Math.sin(t * 2 + n) * 0.12, Math.sin(a) * r);
      }
      const small = crowd ? 0.62 : 1; c.g.scale.setScalar(c.g.scale.x + (small - c.g.scale.x) * Math.min(1, dt * 4));
      c.tg.visible = !crowd || this.picked === c.key;
      c.tg.position.y = 1.2 + (crowd ? 0.9 : (k % 2) * 0.55);   // neighbours' names at two heights
      c.m.rotation.z = Math.PI / 2 + Math.sin(t + n) * 0.2; c.m.rotation.y = -a;
      const col = { good: 0x6dffb0, fix: 0xff6b8a, bad: 0x666a77, done: 0x5ce1ff }[c.state];
      c.m.material.emissive.set(col ?? c.color); c.m.material.emissiveIntensity = c.state === "fix" ? 0.6 + Math.abs(Math.sin(t * 4)) : 0.9;
    });
    this.fx = this.fx.filter((f) => {
      f.life -= dt;
      if (f.kind === "fade") f.m.material.opacity = Math.max(0, f.life / f.max);
      if (f.kind === "spark") { f.v.y -= dt * 12; f.m.position.addScaledVector(f.v, dt); f.m.material.opacity = f.life / f.max; }
      if (f.kind === "orb") {
        const p = Math.min(1, Math.max(0, (f.max - f.life - f.delay) / 1.2));
        f.m.position.lerpVectors(f.from, f.at, p);
        if (p >= 1) { if (f.bad) { f.m.position.y += dt * 6; f.m.position.x += dt * 4; } else f.m.position.lerp(zonePos(2).setY(1), dt * 1.5); }
      }
      if (f.life > 0) return true;
      this.scene.remove(f.m); f.m.geometry?.dispose(); f.m.material?.dispose(); return false;
    });
    this.renderer.render(this.scene, this.camera);
  }
}
