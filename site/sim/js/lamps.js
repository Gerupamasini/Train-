// 前照灯と尾灯: 灯の場所、点け方、にじみ、トンネルの中で前を照らす光
//
// 灯の場所は、GLB の目印のノード（<号車>_Lamp_<役割>_<L|R>。原点 = 灯の中心、大きさ = 半径）から読む。
// 目印の無いモデルでは、材質の名前で見分けたレンズの形から求める。
import * as THREE from "three";

// 材質の名前で見分ける灯
const HEAD = /^(Headlight_(On|Off)|\w+_lens)$/, TAIL = /^(TailLight_(On|Off)|\w+_tail)$/;
// 前照灯に合わせて光る、灯室の壁とレンズの縁
const GLOW = /^\w+_(lens_rim|lamp_house)$/;
const kindOf = (n) => (HEAD.test(n) ? "head" : TAIL.test(n) ? "tail" : GLOW.test(n) ? `glow-${n}` : "");

const WARM = [1, 0.82, 0.55], RED = [1, 0.06, 0.03];

/**
 * 灯の材質をそろえる。返り値の of(mesh, turned) は、灯でなければ null、灯なら {kind, set(end)}。
 * end = 車両の中で灯が向いている側（±1）、turned = 逆向きにつないだ車両か。set の返り値は {head, tail, off} の材質
 */
export async function lampSet(gltf) {
  const names = (gltf.userData.gltfExtensions?.KHR_materials_variants?.variants || []).map((v) => v.name);
  const sets = new Map(), lamps = {};
  const meshes = [];
  gltf.scene.traverse((o) => o.isMesh && meshes.push(o));
  for (const o of meshes) {
    // 点け方の切り替えを持つモデル。Forward は +x へ走るとき、Reverse は -x へ走るとき
    const maps = o.userData.gltfExtensions?.KHR_materials_variants?.mappings;
    if (maps && names.includes("Forward")) {
      const by = {};
      for (const q of maps) {
        const m = await gltf.parser.getDependency("material", q.material);
        for (const v of q.variants) by[names[v]] = m;
      }
      const m = { on: by.Forward || o.material, back: by.Reverse || o.material, off: by.Off || o.material };
      sets.set(o, (out) => (out > 0 ? { head: m.on, tail: m.back, off: m.off } : { head: m.back, tail: m.on, off: m.off }));
      continue;
    }
    const n = o.material.name;
    if (HEAD.test(n)) lamps[/Off$/.test(n) ? "headOff" : "headOn"] ||= o.material;
    if (TAIL.test(n)) lamps[/_On$/.test(n) ? "tailOn" : "tailOff"] ||= o.material;
    if (GLOW.test(n) && !lamps[n]) {
      const off = o.material.clone();
      off.emissive = new THREE.Color(0, 0, 0);
      lamps[n] = { head: o.material, tail: off, off };
    }
  }
  const lit = (src, c, i) => {
    const m = src.clone();
    m.emissive = new THREE.Color(...c);
    m.emissiveMap = null;
    m.emissiveIntensity = i;
    return m;
  };
  const h = lamps.headOn || lamps.headOff, t = lamps.tailOff || lamps.tailOn;
  if (h) {
    const o = lamps.headOff, off = o && o.emissiveIntensity * o.emissive.r < 0.01 ? o : lit(h, [0, 0, 0], 0);
    lamps.head = { head: lit(h, [1, 0.93, 0.8], 26), tail: off, off };
  }
  if (t) {
    const off = lit(t, [0, 0, 0], 0);
    const on = lit(t, [1, 0.012, 0.006], 2.6); // これより強いと、赤が桃色に飛ぶ
    on.color.setRGB(0.12, 0.003, 0.003);
    on.map = null;
    lamps.tail = { head: off, tail: on, off };
  }
  return {
    of(o, turned) {
      if (sets.has(o)) return { kind: `set-${o.material.name}`, set: (end) => sets.get(o)(turned ? -end : end) };
      const kind = kindOf(o.material.name);
      return kind ? { kind, set: () => lamps[kind.replace("glow-", "")] } : null;
    },
  };
}

/** 車両 1 両の灯の場所 [{p, end, kind, r, color}]。items = [{mesh, matrix, lamp}]、座標は車両の中 */
export function lampSpots(root, inv, items) {
  const out = [];
  root.traverse((o) => {
    const m = /_Lamp_(\w+)_[LR]$/.exec(o.userData.name || o.name);
    if (!m) return;
    const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
    inv.clone().multiply(o.matrixWorld).decompose(p, q, s);
    const end = Math.sign(p.x), on = items.filter((i) => i.lamp).flatMap((i) => Object.values(i.lamp.set(end))).find((a) => a.name.endsWith(`_${m[1]}_on`));
    const c = on ? on.emissive.toArray() : WARM;
    out.push({ p, end, kind: c[0] > 4 * c[1] ? "tail" : "head", r: s.x, color: c });
  });
  if (out.length) return out;
  const v = new THREE.Vector3(), groups = [];
  for (const { mesh, matrix, lamp } of items) {
    if (lamp?.kind !== "head" && lamp?.kind !== "tail") continue;
    const P = mesh.geometry.attributes.position, step = Math.max(1, Math.floor(P.count / 2500));
    for (let i = 0; i < P.count; i += step) {
      v.fromBufferAttribute(P, i).applyMatrix4(matrix);
      if (Math.abs(v.x) < 4) continue;
      let g = groups.find((q) => q.kind === lamp.kind && q.p.distanceTo(v) < 0.22);
      if (!g) groups.push((g = { kind: lamp.kind, p: v.clone(), n: 0, pts: [] }));
      g.p.multiplyScalar(g.n).add(v).divideScalar(++g.n);
      g.pts.push(v.clone());
    }
  }
  for (let i = groups.length - 1; i > 0; i--) {              // 分かれてしまった同じ灯をまとめる
    const j = groups.findIndex((q, k) => k < i && q.kind === groups[i].kind && q.p.distanceTo(groups[i].p) < 0.24);
    if (j < 0) continue;
    const [g] = groups.splice(i, 1), a = groups[j];
    a.p.multiplyScalar(a.n).addScaledVector(g.p, g.n).divideScalar((a.n += g.n));
    a.pts.push(...g.pts);
  }
  return groups.map((g) => ({
    p: g.p, end: Math.sign(g.p.x), kind: g.kind, color: g.kind === "tail" ? RED : WARM,
    r: Math.min(0.14, Math.max(0.05, g.pts.reduce((a, q) => Math.max(a, q.distanceTo(g.p)), 0))),
  }));
}

const VERT = /* glsl */ `
attribute vec3 tint;
attribute vec2 look; // 半径 (m)、濃さ
uniform float scale;
varying vec4 vC;
void main() {
  vec4 p = modelViewMatrix * vec4(position, 1.0);
  float d = max(length(p.xyz), 0.1);
  float px = max(look.x * scale / d, 0.011 * scale);
  gl_PointSize = min(2.0 * px, 700.0);
  vC = vec4(tint, look.y);
  // 車体の丸みに隠れないよう、見える位置は変えずに手前へ寄せる
  gl_Position = projectionMatrix * vec4(p.xyz * (1.0 - min(0.5, 0.9 / d)), 1.0);
}`;
const FRAG = /* glsl */ `
varying vec4 vC;
void main() {
  float r = length(gl_PointCoord - 0.5) * 2.0;
  if (r > 1.0) discard;
  float edge = (1.0 - r) * (1.0 - r);
  float halo = edge * (0.14 + 0.62 / (1.0 + 30.0 * r * r));
  float core = exp(-55.0 * r * r);
  float red = step(4.0 * vC.g, vC.r); // 尾灯は、芯もにじみも赤いまま
  vec3 c = (pow(vC.rgb, vec3(mix(0.45, 0.9, red))) * halo + mix(vC.rgb, vec3(1.0), mix(0.6, 0.12, red)) * core) * vC.a;
  gl_FragColor = vec4(c, max(c.r, max(c.g, c.b))); // 明るい背景の上でも色が残るよう、背景を同じだけ隠す
}`;

/** 列車 1 本の、灯のにじみ。灯はどれも、光の向きに近い所から見るほど強い */
export class LampGlow {
  constructor(parent, max = 16) {
    this.max = max;
    const g = (this.g = new THREE.BufferGeometry());
    for (const [k, n] of [["position", 3], ["tint", 3], ["look", 2]]) g.setAttribute(k, new THREE.BufferAttribute(new Float32Array(max * n), n).setUsage(THREE.DynamicDrawUsage));
    this.mat = new THREE.ShaderMaterial({
      uniforms: { scale: { value: 500 } }, vertexShader: VERT, fragmentShader: FRAG,
      transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, toneMapped: false,
    });
    this.o = new THREE.Points(g, this.mat);
    this.o.frustumCulled = false;
    this.o.renderOrder = 6;
    const size = new THREE.Vector2();
    this.o.onBeforeRender = (r, _s, cam) => {
      r.getDrawingBufferSize(size);
      this.mat.uniforms.scale.value = (size.y / 2) * cam.projectionMatrix.elements[5];
    };
    parent.add(this.o);
    this.begin();
  }

  begin() {
    this.n = 0;
  }

  /** p, dir: 世界座標での位置と光の向き。dark: まわりの暗さ (0–1) */
  add(p, dir, spot, cam, dark) {
    const v = V.subVectors(cam, p), d = v.length(), cos = v.dot(dir) / d, tail = spot.kind === "tail";
    if (cos <= 0 || this.n >= this.max) return;
    const near = Math.min(1, Math.max(0, (d - 1) / 11));
    const k = (tail ? 0.8 * cos ** 1.5 : cos ** 2) * (0.35 + 0.65 * near) * (0.75 + 0.25 * dark) * Math.exp(-((0.00025 * d) ** 2));
    if (k < 0.01) return;
    const i = this.n++, a = this.g.attributes;
    a.position.setXYZ(i, p.x, p.y, p.z);
    a.tint.setXYZ(i, ...spot.color);
    a.look.setXY(i, (tail ? 0.36 : 11 * spot.r) * (1 + 0.8 * dark), k);
  }

  end() {
    this.g.setDrawRange(0, this.n);
    this.o.visible = this.n > 0;
    for (const a of Object.values(this.g.attributes)) a.needsUpdate = true;
  }

  dispose() {
    this.g.dispose();
    this.mat.dispose();
    this.o.removeFromParent();
  }
}

const V = new THREE.Vector3(), P = new THREE.Vector3(), D = new THREE.Vector3();

/** トンネルの中の光: カメラが入ると暗さに合わせてまわりの光を弱め、いちばん近い列車の前照灯で前を照らす */
export class TunnelLight {
  constructor(scene, ground) {
    this.scene = scene;
    this.ground = ground;
    this.dark = 0;
    this.last = null;
    // 灯を出し入れすると材質の作り直しで止まるので、いつも置いておき、強さだけを変える
    this.light = new THREE.SpotLight(0xfff0d6, 0, 420, 0.62, 1, 0.45);
    scene.add(this.light, this.light.target);
  }

  /** 地面の下にいるか */
  under(p) {
    return this.ground.height(p.x, p.z) > p.y + 1.5;
  }

  /** cam: カメラの位置、views: [TrainView]、saloon: 客室にいるか（車内の明かりがあるので、暗くしない） */
  update(cam, views, saloon = false) {
    const now = performance.now(), jump = !this.last || this.last.distanceTo(cam) > 60;
    const dt = Math.min(0.1, (now - (this.at ?? now)) / 1000), goal = this.under(cam) ? 1 : 0;
    this.at = now;
    this.last = (this.last || new THREE.Vector3()).copy(cam);
    this.dark = jump ? goal : this.dark + (goal - this.dark) * (1 - Math.exp(-dt * 3.5));
    this.scene.environmentIntensity = 1 - (saloon ? 0.3 : 0.7) * this.dark;

    let best = null, near = 900;
    for (const w of views) {
      if (!w.headlight(P, D)) continue;
      const d = P.distanceTo(cam);
      if (d < near) [best, near] = [w, d];
    }
    let power = 0;
    if (best) {
      best.headlight(P, D);
      if (this.under(P)) power = 26;
      this.light.position.copy(P).addScaledVector(D, 0.6);
      this.light.target.position.copy(P).addScaledVector(D, 60).y -= 1.2;
      this.light.target.updateMatrixWorld();
    }
    this.light.intensity = jump || !best ? power : this.light.intensity + (power - this.light.intensity) * (1 - Math.exp(-dt * 5));
  }
}
