// Blender で作った部品キット（GLB）の読み込みと、線形に沿わせた組み立て。
//
// 部品は名前で引く。同じ部品が並んでいるだけの見本配置なので、最初の 1 つの形だけを使う。
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder); // 公開しているサイトの GLB は圧縮してある
export const loadGLTF = (url, onProgress) => new Promise((ok, ng) => loader.load(url, ok, onProgress, (e) => ng(new Error(`${url} を読み込めません: ${e?.message || e}`))));

const baseName = (n) => n.replace(/_LOD1/, "").replace(/([._]\d+)+$/, "").replace(/(Rail_[LR])\d+$/, "$1");

/** glTF の部品 1 つ分: 材質ごとの頂点データ */
function readMesh(mesh, materials) {
  const g = mesh.geometry;
  const n = g.attributes.position.count;
  const uv = g.attributes.uv;
  return {
    geometry: g, count: n,
    pos: g.attributes.position.array, nor: g.attributes.normal.array,
    uv: uv ? (uv.array instanceof Float32Array ? uv.array : Float32Array.from({ length: n * 2 }, (_, i) => (i & 1 ? uv.getY(i >> 1) : uv.getX(i >> 1)))) : new Float32Array(n * 2),
    idx: g.index.array,
    mat: materials.get(mesh.material.name) || mesh.material,
  };
}

/** キットを読む。返り値: {parts: {名前: [primitive]}, lod: {名前: [primitive]}, extras, materials} */
export async function loadKit(entry) {
  const [full, lite] = await Promise.all([loadGLTF(entry.full), entry.lite ? loadGLTF(entry.lite) : null]);
  const materials = new Map();
  const collect = (gltf) => {
    const parts = {};
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      if (!o.isMesh) return;
      // 材質が 1 つの部品は Mesh そのもの、複数なら同じ名前の Group の下に Mesh が並ぶ
      const owner = o.userData.name ? o : o.parent;
      const raw = owner.userData?.name || owner.name;
      const name = baseName(raw);
      const p = (parts[name] ||= { owner, list: [] });
      if (p.owner === owner) p.list.push(readMesh(o, materials));
    });
    return Object.fromEntries(Object.entries(parts).map(([k, v]) => [k, v.list]));
  };
  full.scene.traverse((o) => {
    if (o.isMesh && !materials.has(o.material.name)) materials.set(o.material.name, o.material);
  });
  const parts = collect(full), lod = lite ? collect(lite) : {};
  let extras = {};
  full.scene.traverse((o) => {
    if (o.userData && "module" in o.userData) extras = o.userData;
  });
  return { parts, lod, extras, materials };
}

// ---- 線路に沿った座標 --------------------------------------------------------

const o = {};
/**
 * 線路上の s での枠。roll = true ならカントで傾ける。
 * 返り値の配列: [位置 xyz, 前 xyz, 上 xyz, 右 xyz]。端を越えた分は接線方向に延ばす。
 */
export function frameAt(path, s, roll = true, dy = 0, out = new Float64Array(12)) {
  path.at(s, o);
  const over = s < 0 ? s : s > path.length ? s - path.length : 0;
  const cg = 1 / Math.sqrt(1 + o.g * o.g), sg = o.g * cg;
  const ct = Math.cos(o.th), st = Math.sin(o.th);
  const fx = ct * cg, fy = sg, fz = st * cg;
  let rx = -st, ry = 0, rz = ct;
  // 上 = 右 × 前
  let ux = ry * fz - rz * fy, uy = rz * fx - rx * fz, uz = rx * fy - ry * fx;
  let lift = dy;
  if (roll && o.c) {
    const a = Math.asin(o.c / path.gauge), c = Math.cos(a), w = Math.sin(a);
    const X = rx * c - ux * w, Y = ry * c - uy * w, Z = rz * c - uz * w;
    ux = ux * c + rx * w;
    uy = uy * c + ry * w;
    uz = uz * c + rz * w;
    rx = X;
    ry = Y;
    rz = Z;
    lift += Math.abs(o.c) / 2;
  }
  out[0] = o.x + fx * over;
  out[1] = o.y + fy * over + lift;
  out[2] = o.z + fz * over;
  out[3] = fx;
  out[4] = fy;
  out[5] = fz;
  out[6] = ux;
  out[7] = uy;
  out[8] = uz;
  out[9] = rx;
  out[10] = ry;
  out[11] = rz;
  return out;
}

/** 枠と局所座標から行列を作る（origin を原点とする） */
export function frameMatrix(f, origin, x = 0, y = 0, z = 0, { turn = false, sx = 1, sy = 1, sz = 1 } = {}, m = new THREE.Matrix4()) {
  const q = turn ? -1 : 1;
  const px = f[0] + f[3] * x + f[6] * y + f[9] * z - origin.x;
  const py = f[1] + f[4] * x + f[7] * y + f[10] * z - origin.y;
  const pz = f[2] + f[5] * x + f[8] * y + f[11] * z - origin.z;
  return m.set(
    f[3] * q * sx, f[6] * sy, f[9] * q * sz, px,
    f[4] * q * sx, f[7] * sy, f[10] * q * sz, py,
    f[5] * q * sx, f[8] * sy, f[11] * q * sz, pz,
    0, 0, 0, 1,
  );
}

// ---- 結合 -------------------------------------------------------------------

class Buf {
  constructor(T, n) {
    this.a = new T(n);
    this.n = 0;
  }

  need(k) {
    if (this.n + k <= this.a.length) return;
    const b = new this.a.constructor(Math.max(this.a.length * 2, this.n + k));
    b.set(this.a.subarray(0, this.n));
    this.a = b;
  }
}

/** 材質ごとに頂点をためて、最後に Mesh にする */
export class Builder {
  /** bake: put した部品も InstancedMesh にせず結合する（遠くの区間の描画回数を減らす） */
  constructor(origin, bake = false) {
    this.origin = origin;
    this.bake = bake;
    this.mats = new Map();
    this.inst = new Map();
  }

  _of(mat) {
    let b = this.mats.get(mat);
    if (!b) this.mats.set(mat, (b = { pos: new Buf(Float32Array, 6000), nor: new Buf(Float32Array, 6000), uv: new Buf(Float32Array, 4000), idx: new Buf(Uint32Array, 9000) }));
    return b;
  }

  /**
   * 部品を曲げながら追加する。
   * frame(x): 部品の x から枠を返す。turn: 左右前後を入れ替える（180° 回転）。len: 部品の長さ（turn のとき使う）
   * mirror: 左右だけを裏返す。dy, dz: ずらし、sx, sy, sz: 倍率、adjust(v, 枠): 最後に局所座標を直す
   */
  bend(prims, frame, { turn = false, mirror = false, len = 0, dy = 0, dz = 0, sx = 1, sy = 1, sz = 1, adjust = null } = {}) {
    const { x: ox, y: oy, z: oz } = this.origin;
    const cache = new Map();
    const v = [0, 0, 0];
    for (const p of prims) {
      const b = this._of(p.mat), n = p.count, base = b.pos.n / 3;
      b.pos.need(n * 3);
      b.nor.need(n * 3);
      b.uv.need(n * 2);
      b.idx.need(p.idx.length);
      const P = b.pos.a, N = b.nor.a, q = turn ? -1 : 1, qz = mirror ? -q : q;
      let w = b.pos.n;
      for (let i = 0; i < n; i++, w += 3) {
        let x = p.pos[i * 3] * sx;
        if (turn) x = len * sx - x;
        v[0] = x;
        v[1] = p.pos[i * 3 + 1] * sy + dy;
        v[2] = p.pos[i * 3 + 2] * qz * sz + dz;
        const k = Math.round(x * 1000);
        let f = cache.get(k);
        if (!f) cache.set(k, (f = frame(x)));
        if (adjust) adjust(v, f);
        const y = v[1], z = v[2];
        P[w] = f[0] + f[6] * y + f[9] * z - ox;
        P[w + 1] = f[1] + f[7] * y + f[10] * z - oy;
        P[w + 2] = f[2] + f[8] * y + f[11] * z - oz;
        const a = p.nor[i * 3] * q, c = p.nor[i * 3 + 1], d = p.nor[i * 3 + 2] * qz;
        N[w] = f[3] * a + f[6] * c + f[9] * d;
        N[w + 1] = f[4] * a + f[7] * c + f[10] * d;
        N[w + 2] = f[5] * a + f[8] * c + f[11] * d;
      }
      b.pos.n = b.nor.n = w;
      b.uv.a.set(p.uv, b.uv.n);
      b.uv.n += n * 2;
      const I = b.idx.a, m = b.idx.n;
      const fl = mirror ? 1 : 0;
      for (let i = 0; i < p.idx.length; i += 3) {
        I[m + i] = p.idx[i] + base;
        I[m + i + 1] = p.idx[i + 1 + fl] + base;
        I[m + i + 2] = p.idx[i + 2 - fl] + base;
      }
      b.idx.n += p.idx.length;
    }
  }

  /** 同じ形をたくさん置く */
  put(prims, matrix) {
    if (this.bake) {
      const m = matrix.elements, { x, y, z } = this.origin;
      const f = [m[12] + x, m[13] + y, m[14] + z, m[0], m[1], m[2], m[4], m[5], m[6], m[8], m[9], m[10]];
      this.bend(prims, (d) => {
        const g = f.slice();
        for (let i = 0; i < 3; i++) g[i] += m[i] * d;
        return g;
      });
      return;
    }
    let l = this.inst.get(prims);
    if (!l) this.inst.set(prims, (l = []));
    l.push(matrix.clone());
  }

  /** Mesh をまとめた Group を返す */
  finish({ cast = true, receive = true } = {}) {
    const g = new THREE.Group();
    g.position.set(this.origin.x, this.origin.y, this.origin.z);
    for (const [mat, b] of this.mats) {
      if (!b.idx.n) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(b.pos.a.slice(0, b.pos.n), 3));
      geo.setAttribute("normal", new THREE.BufferAttribute(b.nor.a.slice(0, b.nor.n), 3));
      geo.setAttribute("uv", new THREE.BufferAttribute(b.uv.a.slice(0, b.uv.n), 2));
      geo.setIndex(new THREE.BufferAttribute(b.pos.n / 3 < 65536 ? new Uint16Array(b.idx.a.subarray(0, b.idx.n)) : b.idx.a.slice(0, b.idx.n), 1));
      const m = new THREE.Mesh(geo, mat);
      m.castShadow = cast;
      m.receiveShadow = receive;
      g.add(m);
    }
    for (const [prims, list] of this.inst) {
      for (const p of prims) {
        const m = new THREE.InstancedMesh(p.geometry, p.mat, list.length);
        list.forEach((x, i) => m.setMatrixAt(i, x));
        m.computeBoundingSphere();
        m.castShadow = cast;
        m.receiveShadow = receive;
        m.userData.shared = true;
        g.add(m);
      }
    }
    g.updateMatrixWorld(true);
    g.traverse((x) => (x.matrixAutoUpdate = false));
    return g;
  }
}

export function disposeGroup(g) {
  g.traverse((m) => {
    if (m.isInstancedMesh) m.dispose();
    else if (m.isMesh || m.isLineSegments) m.geometry.dispose();
  });
  g.removeFromParent();
}
