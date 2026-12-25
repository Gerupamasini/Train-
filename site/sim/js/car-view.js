// 車両の描画。紹介ページと同じ GLB を、車体・台車・輪軸に分けて線路の上に並べる。
import * as THREE from "three";
import { loadGLTF } from "./kit.js";
import { noise } from "./ground.js";

const HEAD = /^(Headlight_(On|Off)|\w+_lens)$/, TAIL = /^(TailLight_(On|Off)|\w+_tail)$/;
// 前照灯に合わせて光る、灯室の壁とレンズの縁
const GLOW = /^\w+_(lens_rim|lamp_house)$/;
const lampKind = (n) => (HEAD.test(n) ? "head" : TAIL.test(n) ? "tail" : GLOW.test(n) ? `glow-${n}` : "");

/** 同じ材質の形を 1 つにまとめる。たくさん使い回している形（座席など）は InstancedMesh のままにする */
function pack(items) {
  const uses = new Map();
  for (const it of items) uses.set(it.mesh.geometry, (uses.get(it.mesh.geometry) || 0) + 1);
  const groups = new Map(), inst = new Map();
  for (const it of items) {
    const g = it.mesh.geometry, mat = it.mesh.material;
    const tris = g.index.count / 3, n = uses.get(g);
    let lamp = "";
    const kind = lampKind(mat.name);
    if (kind) {
      g.computeBoundingBox();
      const c = g.boundingBox.getCenter(new THREE.Vector3()).applyMatrix4(it.matrix);
      if (Math.abs(c.x) > 4) lamp = `${kind}:${Math.sign(c.x)}`;
    }
    if (!lamp && n >= 3 && tris * n > 3000 && it.matrix.determinant() > 0) {
      const k = `${g.uuid}|${mat.uuid}`;
      if (!inst.has(k)) inst.set(k, { g, mat, list: [] });
      inst.get(k).list.push(it.matrix);
      continue;
    }
    const k = `${mat.uuid}|${lamp}|${g.attributes.color ? "c" : ""}`;
    if (!groups.has(k)) groups.set(k, { mat, lamp, list: [] });
    groups.get(k).list.push({ g, m: it.matrix });
  }
  const out = [];
  const v = new THREE.Vector3(), nm = new THREE.Matrix3();
  for (const { mat, lamp, list } of groups.values()) {
    const nv = list.reduce((a, q) => a + q.g.attributes.position.count, 0), ni = list.reduce((a, q) => a + q.g.index.count, 0);
    const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), uv = new Float32Array(nv * 2);
    const idx = nv < 65536 ? new Uint16Array(ni) : new Uint32Array(ni);
    let a = 0, b = 0;
    for (const { g, m } of list) {
      const P = g.attributes.position, Q = g.attributes.normal, U = g.attributes.uv, I = g.index.array;
      nm.getNormalMatrix(m);
      for (let i = 0; i < P.count; i++) {
        v.fromBufferAttribute(P, i).applyMatrix4(m).toArray(pos, (a + i) * 3);
        v.fromBufferAttribute(Q, i).applyMatrix3(nm).normalize().toArray(nor, (a + i) * 3);
        if (U) {
          uv[(a + i) * 2] = U.getX(i);
          uv[(a + i) * 2 + 1] = U.getY(i);
        }
      }
      const fl = m.determinant() < 0 ? 1 : 0;
      for (let i = 0; i < I.length; i += 3) {
        idx[b + i] = I[i] + a;
        idx[b + i + 1] = I[i + 1 + fl] + a;
        idx[b + i + 2] = I[i + 2 - fl] + a;
      }
      a += P.count;
      b += I.length;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
    g.setIndex(new THREE.BufferAttribute(idx, 1));
    g.computeBoundingSphere();
    out.push({ g, mat, lamp });
  }
  for (const { g, mat, list } of inst.values()) out.push({ g, mat, lamp: "", list });
  return out;
}

const pause = () => new Promise((r) => setTimeout(r, 0));

/** GLB を、編成の中の車両ごとの部品に分ける */
async function dissect(gltf, nodes) {
  gltf.scene.updateMatrixWorld(true);
  const cars = new Map();
  for (const name of nodes) {
    let root = gltf.scene;
    if (name) {
      root = null;
      gltf.scene.traverse((o) => {
        if (!root && !o.isMesh && (o.userData.name || o.name).startsWith(`${name}_`) && /^Car\d_E\d/.test(o.userData.name || o.name)) root = o;
      });
      if (!root) throw new Error(`車両 ${name} が見つかりません`);
    }
    const inv = root.matrixWorld.clone().invert();
    const body = [], bogies = new Map();
    root.traverse((o) => {
      if (!o.isMesh || !o.geometry.index) return;
      const m = inv.clone().multiply(o.matrixWorld);
      let wheel = null, bogie = null;
      for (let p = o; p && p !== root; p = p.parent) {
        const n = p.userData.name || p.name;
        if (!wheel && /Wheelset/.test(n)) wheel = p;
        if (/Bogie/.test(n) && !/Bogies/.test(n) && !/Wheelset/.test(n)) bogie = p;
      }
      // LOD1 では輪軸が台車の子でないことがあるので、位置で台車に割り当てる
      const at = (p) => new THREE.Vector3().setFromMatrixPosition(inv.clone().multiply(p.matrixWorld));
      if (!wheel && !bogie) return void body.push({ mesh: o, matrix: m });
      const x = at(bogie || wheel).x;
      const k = x > 0 ? 1 : -1;
      if (!bogies.has(k)) bogies.set(k, { items: [], wheels: new Map() });
      const g = bogies.get(k);
      if (wheel) {
        const c = at(wheel);
        const w = c.x.toFixed(2);
        if (!g.wheels.has(w)) g.wheels.set(w, { x: c.x, y: c.y, items: [] });
        g.wheels.get(w).items.push({ mesh: o, matrix: new THREE.Matrix4().makeTranslation(-c.x, -c.y, 0).multiply(m) });
      } else g.items.push({ mesh: o, matrix: m });
    });
    const car = { body: pack(body), bogies: {} };
    await pause();
    for (const [k, g] of bogies) car.bogies[k] = { draws: g.items, wheels: [...g.wheels.values()].map((w) => ({ x: w.x, y: w.y, draws: pack(w.items) })) };
    cars.set(name, car);
    await pause();
  }
  // 台車の部品は、台車の中心を原点にする（中心は VEHICLES の b）
  return cars;
}

const cache = new Map();

/** 1 種類の車両（形式 + 塗装 + 詳細度）を読む */
export function loadCars(url, def, onProgress) {
  if (cache.has(url)) return cache.get(url);
  const nodes = [...new Set(def.consist(def.defaultUnits).cars.map((c) => c.node))];
  const p = loadGLTF(url, onProgress).then(async (gltf) => {
    const cars = await dissect(gltf, nodes);
    const spec = def.consist(def.defaultUnits).cars;
    for (const [name, car] of cars) {
      const b = spec.find((c) => c.node === name).b;
      for (const k of [1, -1]) {
        const g = car.bogies[k];
        if (!g) continue;
        const x = k > 0 ? b[0] : b[1];
        const back = new THREE.Matrix4().makeTranslation(-x, 0, 0);
        g.draws = pack(g.draws.map((q) => ({ mesh: q.mesh, matrix: back.clone().multiply(q.matrix) })));
        for (const w of g.wheels) w.x -= x;
      }
    }
    const lamps = {};
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      const n = o.material.name;
      if (HEAD.test(n)) lamps[/Off$/.test(n) ? "headOff" : "headOn"] ||= o.material;
      if (TAIL.test(n)) lamps[/_On$/.test(n) ? "tailOn" : "tailOff"] ||= o.material;
      if (GLOW.test(n) && !lamps[`glow-${n}On`]) {
        const off = o.material.clone();
        off.emissive = new THREE.Color(0, 0, 0);
        lamps[`glow-${n}On`] = o.material;
        lamps[`glow-${n}Off`] = off;
      }
    });
    const lit = (src, c, i) => {
      const m = src.clone();
      m.emissive = new THREE.Color(...c);
      m.emissiveMap = null;
      m.emissiveIntensity = i;
      return m;
    };
    const h = lamps.headOn || lamps.headOff, t = lamps.tailOff || lamps.tailOn;
    if (h) {
      lamps.headOn = lit(h, [1, 0.93, 0.8], 26);
      lamps.headOff ||= lit(h, [0, 0, 0], 0);
      if (lamps.headOff.emissiveIntensity * lamps.headOff.emissive.r > 0.01) lamps.headOff = lit(h, [0, 0, 0], 0);
    }
    if (t) {
      lamps.tailOn = lit(t, [1, 0.03, 0.015], 14);
      lamps.tailOff = lit(t, [0, 0, 0], 0);
    }
    return { cars, lamps };
  });
  cache.set(url, p);
  p.catch(() => cache.delete(url));
  return p;
}

const F = {}, A = new THREE.Vector3(), B = new THREE.Vector3(), X = new THREE.Vector3(), Y = new THREE.Vector3(), Z = new THREE.Vector3(), UP = new THREE.Vector3();

/** 列車の route 上の u での枠（位置・前・上）を求める */
function pose(train, u, pos, fwd, up) {
  train.route.frame(u, F);
  const cg = 1 / Math.sqrt(1 + F.g * F.g), ct = Math.cos(F.th), st = Math.sin(F.th);
  fwd.set(ct * cg, F.g * cg, st * cg);
  const a = F.c ? Math.asin(F.c / F.edge.path.gauge) : 0;
  Z.set(-st, 0, ct);
  up.crossVectors(Z, fwd).multiplyScalar(Math.cos(a)).addScaledVector(Z, Math.sin(a));
  pos.set(F.x, F.y + Math.abs(F.c) / 2, F.z);
}

const basis = (m, x, up, p) => {
  Z.crossVectors(x, up).normalize();
  Y.crossVectors(Z, x);
  return m.makeBasis(x, Y, Z).setPosition(p);
};

function meshes(draws, parent, lampList) {
  for (const d of draws) {
    let m;
    if (d.list) {
      m = new THREE.InstancedMesh(d.g, d.mat, d.list.length);
      d.list.forEach((x, i) => m.setMatrixAt(i, x));
      m.computeBoundingSphere();
    } else m = new THREE.Mesh(d.g, d.mat);
    const glass = d.mat.transparent;
    m.castShadow = !glass;
    m.receiveShadow = !glass;
    if (glass) m.renderOrder = 2;
    if (d.lamp) lampList.push({ m, kind: d.lamp.split(":")[0], end: Number(d.lamp.split(":")[1]) });
    parent.add(m);
  }
}

/** 列車 1 本の表示 */
export class TrainView {
  constructor(scene, train, urls) {
    this.train = train;
    this.urls = urls; // {full, lite}
    this.root = new THREE.Group();
    scene.add(this.root);
    this.cars = train.cars.map((c) => ({ c, lods: [null, null], shown: -1, matrix: new THREE.Matrix4(), pos: new THREE.Vector3() }));
    this.models = [null, null];
    this.detail = 60; // この距離より近い車両を詳細版にする
    this.ready = this._load(1);
    this.want0 = false;
  }

  _load(i, onProgress) {
    return loadCars(i ? this.urls.lite : this.urls.full, this.train.def, onProgress).then((m) => {
      this.models[i] = m;
    });
  }

  /** 詳細版まで先に読む */
  loadFull() {
    this.want0 = true;
    return this._load(0);
  }

  /** 前の表示と入れ替えるとき、車両の位置を引き継ぐ（車内のカメラが飛ばないように） */
  placeLike(old) {
    this.cars.forEach((c, n) => {
      c.matrix.copy(old.cars[n].matrix);
      c.pos.copy(old.cars[n].pos);
    });
  }

  _make(car, i) {
    const src = this.models[i].cars.get(car.c.node);
    const g = { body: new THREE.Group(), bogies: [], lamps: [], root: new THREE.Group() };
    meshes(src.body, g.body, g.lamps);
    g.root.add(g.body);
    for (const k of [1, -1]) {
      const b = src.bogies[k];
      if (!b) continue;
      const q = { g: new THREE.Group(), wheels: [], x: k > 0 ? car.c.b[0] : car.c.b[1] };
      meshes(b.draws, q.g, g.lamps);
      for (const w of b.wheels) {
        const h = new THREE.Group();
        h.position.set(w.x, w.y, 0);
        meshes(w.draws, h, g.lamps);
        q.g.add(h);
        q.wheels.push(h);
      }
      q.g.matrixAutoUpdate = false;
      g.root.add(q.g);
      g.bogies.push(q);
    }
    g.body.matrixAutoUpdate = false;
    this.root.add(g.root);
    return g;
  }

  /** 各車両の位置と向きを、列車のいまの位置に合わせる。車内からの視点は、この後で決める */
  place(time) {
    const t = this.train, v = t.v;
    this.cars.forEach((car, n) => {
      const { c } = car;
      pose(t, t.u + c.c + c.sgn * c.b[0], A, X, UP);
      const ux = UP.x, uy = UP.y, uz = UP.z;
      pose(t, t.u + c.c + c.sgn * c.b[1], B, X, UP);
      UP.set(UP.x + ux, UP.y + uy, UP.z + uz).normalize();
      X.subVectors(A, B).normalize();
      car.pos.copy(A).addScaledVector(X, -c.b[0]);
      // 走行中のわずかな揺れ
      const sway = Math.min(1, v / 25), w = time * 1.3 + n * 7.3;
      car.pos.y += 0.004 * sway * noise(w * 1.7, n);
      UP.addScaledVector(Z.crossVectors(X, UP), 0.0035 * sway * noise(w, n + 9.5)).normalize();
      basis(car.matrix, X, UP, car.pos);
    });
  }

  /** cam: カメラの位置。inside: 車内から見ている車両の番号（-1 なら外から） */
  update(cam, time, { inside = -1, full = true } = {}) {
    const t = this.train;
    const heading = t.heading;
    let best = Infinity;
    this.place(time);
    this.cars.forEach((car, n) => {
      const { c } = car;
      const d = Math.max(0, car.pos.distanceTo(cam) - 12);
      best = Math.min(best, d);
      let want = (n === inside || d < this.detail) && full && this.models[0] ? 0 : 1;
      if (!this.models[want]) want = this.models[1] ? 1 : this.models[0] ? 0 : -1;
      if (want >= 0 && !car.lods[want]) car.lods[want] = this._make(car, want);
      car.shown = want;
      car.lods.forEach((g, i) => {
        if (!g) return;
        g.root.visible = i === want;
        if (i !== want) return;
        // 詳細版がまだ無いとき、運転台の視界をふさがないように先頭車を隠す
        g.body.visible = !(n === inside && i === 1);
        g.body.matrix.copy(car.matrix);
        g.body.matrixWorldNeedsUpdate = true;
        for (const b of g.bogies) {
          pose(t, t.u + c.c + c.sgn * b.x, A, X, UP);
          basis(b.g.matrix, X.multiplyScalar(c.sgn), UP, A);
          b.g.matrixWorldNeedsUpdate = true;
          for (const h of b.wheels) h.rotation.z = (-c.sgn * t.odo) / t.def.wheelR;
        }
        const M = this.models[i].lamps, first = heading > 0 ? 0 : this.cars.length - 1, last = this.cars.length - 1 - first;
        for (const l of g.lamps) {
          const out = l.end * c.sgn; // この灯具が向いている側（u の向き）
          const on = l.kind !== "tail" ? n === first && out === heading : n === last && out === -heading;
          const m = M[l.kind + (on ? "On" : "Off")];
          if (m && l.m.material !== m) l.m.material = m;
        }
      });
    });
    this._clear(inside >= 0);
    this.root.visible = best < 3500;
    if (full && !this.want0 && (best < this.detail * 1.3 || inside >= 0)) {
      this.want0 = true;
      this.loading = true;
      this._load(0).catch((e) => console.warn(e)).finally(() => (this.loading = false));
    }
  }

  /** 車内から見るときは、窓ガラスの映り込みを弱める */
  _clear(on) {
    if (this.clear === on && this.clearOf === this.models[0]) return;
    this.clear = on;
    this.clearOf = this.models[0];
    for (const q of this.models) {
      for (const car of q?.cars.values() || []) {
        for (const { mat: m } of car.body) {
          if (!m.transparent) continue;
          m.userData.look ||= [m.opacity, m.envMapIntensity, m.clearcoat ?? 0];
          const [o, e, c] = m.userData.look;
          m.opacity = on ? o * 0.25 : o;
          m.envMapIntensity = on ? e * 0.2 : e;
          if (m.clearcoat !== undefined) m.clearcoat = on ? 0 : c;
          m.needsUpdate = true;
        }
      }
    }
  }

  /** 車両 n の、車体に固定した点の世界座標と、車体の行列 */
  matrixOf(n) {
    return this.cars[n].matrix;
  }

  dispose() {
    this.root.traverse((m) => m.isInstancedMesh && m.dispose());
    this.root.removeFromParent();
  }
}
