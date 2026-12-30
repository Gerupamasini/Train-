// 沿線の建物。1 棟ずつの位置・大きさ・種類（tools/joetsu/city.py が作る）に合わせて、Blender で作った部品（blender/building）を伸ばして並べる。
import * as THREE from "three";
import { gunzip } from "./terrain.js";

const FAR = 3400, DROP = 1500, SPLIT = 2; // 見せる距離、捨てるまでの余裕 (m)、1 タイルを描く単位に分ける数
const HOUSE = 0, HIP = 1, RC = 2, OFFICE = 3, SHED = 4, CANOPY = 5;
const WALL = { [HOUSE]: "house", [HIP]: "house", [RC]: "rc", [OFFICE]: "office", [SHED]: "shed" };

export class City {
  /** kit: loadKit の結果、index: city.json、read(名前): 展開したバイト列、ground: 地面、ready(x, z): 地形を読み終えたか */
  constructor(scene, kit, index, read, ground, ready) {
    Object.assign(this, { kit, read, ground, ready });
    this.root = new THREE.Group();
    this.root.name = "city";
    scene.add(this.root);
    this.size = index.size;
    const n = SPLIT, s = index.size / n;
    this.tiles = index.tiles.map(([i, j, count]) => ({ i, j, count, x: i * index.size, z: j * index.size, state: 0, data: null, near: 1e9 }));
    this.cells = this.tiles.flatMap((t) => Array.from({ length: n * n }, (_, k) => ({ t, a: k % n, b: Math.floor(k / n), x: t.x + (k % n) * s, z: t.z + Math.floor(k / n) * s, size: s, group: null })));
    this.scale = 1;
    this.pending = 0;
    const X = kit.extras, list = (v) => Array.from({ length: v.length / 3 }, (_, k) => new THREE.Color().setRGB(v[k * 3], v[k * 3 + 1], v[k * 3 + 2], THREE.SRGBColorSpace));
    this.colors = Object.fromEntries(["house", "rc", "office", "shed"].map((k) => [k, list(X[`color_${k}`])]));
    for (const [k, prims] of Object.entries(kit.parts)) for (const p of prims) this._repeat(k, p.mat);
  }

  /** 伸ばした大きさに合わせて、画像を繰り返す（窓の数は整数にする） */
  _repeat(part, m) {
    const f = part.startsWith("Wall_") ? this.kit.extras[`facade_${part.slice(5)}`] : part === "RoofGable" || part === "RoofHip" ? null : undefined;
    if (f === undefined || m.userData.repeat) return;
    m.userData.repeat = true;
    if (m.map) {
      m.map.wrapS = m.map.wrapT = THREE.RepeatWrapping;
      m.map.anisotropy = 8;
    }
    // 壁: 横は窓の幅、縦は階の高さ。屋根: 横も縦も 1 m（流れの長さ）
    const n = f ? `vec2(abs(normal.x) > .5 ? sc.z : sc.x, sc.y) / vec2(${f[0].toFixed(2)}, ${(f[1] || 1e4).toFixed(2)})` : "vec2(abs(normal.x) > .5 ? sc.z : sc.x, length(vec2(sc.y, (abs(normal.x) > .5 ? sc.x : sc.z) * .5)))";
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace("#include <uv_vertex>", `#include <uv_vertex>
#if defined(USE_INSTANCING) && defined(USE_MAP)
  { vec3 sc = vec3(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz), length(instanceMatrix[2].xyz));
    vMapUv = uv * max(vec2(1.0), floor(${n} + .5)); }
#endif`);
    };
    m.customProgramCacheKey = () => `city-${part}`;
  }

  _load(t) {
    if (this.pending > 2) return;
    t.state = 1;
    this.pending++;
    this.read(`${t.i}_${t.j}`).then((b) => {
      const n = b.length / 16, u = (k) => new Uint16Array(b.buffer.slice(b.byteOffset + k * n * 2, b.byteOffset + (k + 1) * n * 2));
      t.data = { n, x: u(0), z: u(1), l: u(2), w: u(3), th: u(4), h: u(5), kind: b.subarray(12 * n, 13 * n), r: b.subarray(13 * n, 14 * n), g: b.subarray(14 * n, 15 * n), b: b.subarray(15 * n, 16 * n) };
      t.state = 2;
    }, (e) => {
      console.error(e);
      t.state = 3;
    }).finally(() => this.pending--);
  }

  /** 1 区画の建物を、部品ごとの InstancedMesh にする */
  _build(c) {
    const D = c.t.data, X = this.kit.extras, half = c.size / 2, ox = c.x + half, oz = c.z + half, oy = this.ground.height(ox, oz);
    const lists = {}, col = new THREE.Color(), roof = new THREE.Color();
    const put = (part, x, y, z, th, L, H, W, color) => {
      const p = (lists[part] ||= { m: [], c: [] }), q = Math.cos(th), s = Math.sin(th);
      p.m.push(q * L, 0, s * L, 0, 0, H, 0, 0, -s * W, 0, q * W, 0, x, y, z, 1);
      p.c.push(color.r, color.g, color.b);
    };
    const s2 = c.size * 32; // タイルの中の区画（位置は 1/32 m 単位）
    let r = 0;
    for (let i = 0; i < D.n; i++) {
      if (Math.floor(D.x[i] / s2) !== c.a || Math.floor(D.z[i] / s2) !== c.b) continue;
      const x = c.t.x + D.x[i] / 32, z = c.t.z + D.z[i] / 32, L = D.l[i] / 20, W = D.w[i] / 20, th = (D.th[i] / 65535) * Math.PI, h = D.h[i] / 10, k = D.kind[i] >> 4;
      const dx = (Math.cos(th) * L) / 2, dz = (Math.sin(th) * L) / 2, ex = (-Math.sin(th) * W) / 2, ez = (Math.cos(th) * W) / 2, G = this.ground;
      const mid = G.height(x, z), low = Math.min(mid, G.height(x + dx + ex, z + dz + ez), G.height(x + dx - ex, z + dz - ez), G.height(x - dx + ex, z - dz + ez), G.height(x - dx - ex, z - dz - ez)) - 0.3;
      const top = mid + h, X0 = x - ox, Z0 = z - oz;
      roof.setRGB(D.r[i] / 255, D.g[i] / 255, D.b[i] / 255, THREE.SRGBColorSpace).multiplyScalar(1.15);
      if (k === CANOPY) {
        put("Box", X0, top - 0.25 - oy, Z0, th, L, 0.25, W, roof);
        col.setScalar(0.45);
        for (const [a, b] of [[1, 1], [1, -1], [-1, 1], [-1, -1]]) put("Box", X0 + dx * a * 0.92 + ex * b * 0.88, low - oy, Z0 + dz * a * 0.92 + ez * b * 0.88, th, 0.16, top - low - 0.2, 0.16, col);
        continue;
      }
      const w = WALL[k], C = this.colors[w][D.kind[i] & 15] || this.colors[w][0], shape = k === HIP ? "hip" : k === HOUSE ? "gable" : k === SHED && W < 45 && L > W * 1.15 ? "shed" : null;
      put(`Wall_${w}`, X0, low - oy, Z0, th, L, top - low, W, C);
      if (shape) {
        const e = X[`eave_${shape}`], p = X[`pitch_${shape}`], rise = (p * W) / 2;
        if (shape !== "hip") put("Gable", X0, top - oy, Z0, th, L, rise, W, C);
        put(shape === "hip" ? "RoofHip" : "RoofGable", X0, top - p * e + 0.06 - oy, Z0, th, L + 2 * e, rise + p * e, W + 2 * e, roof);
      } else {
        const q = Math.min(X.parapet, h * 0.12);
        put("RoofFlat", X0, top - 0.02 - oy, Z0, th, L, q, W, roof);
        if (h > 9 && L * W > 130) {
          const f = ((D.x[i] * 7 + D.z[i] * 13) % 100) / 100 - 0.5;
          put("Box", X0 + dx * f, top - oy, Z0 + dz * f, th, Math.min(7, L * 0.35), 2.8, Math.min(5, W * 0.4), roof);
        }
      }
      r = Math.max(r, Math.hypot(X0, Z0) + L, h + 20);
    }
    const g = (c.group = new THREE.Group());
    g.position.set(ox, oy, oz);
    for (const [part, q] of Object.entries(lists)) {
      const n = q.m.length / 16;
      for (const p of this.kit.parts[part]) {
        const m = new THREE.InstancedMesh(p.geometry, p.mat, n);
        m.instanceMatrix.array.set(q.m);
        m.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(q.c), 3);
        m.boundingSphere = new THREE.Sphere(new THREE.Vector3(), r + 60);
        m.receiveShadow = true;
        g.add(m);
      }
    }
    g.updateMatrixWorld(true);
    g.traverse((m) => (m.matrixAutoUpdate = false));
    this.root.add(g);
  }

  _drop(c) {
    c.group.traverse((m) => m.isInstancedMesh && m.dispose());
    c.group.removeFromParent();
    c.group = null;
  }

  update(cam) {
    const far = FAR * Math.min(1.3, 0.35 + 0.65 * this.scale);
    let best = null, wait = 0;
    for (const t of this.tiles) t.near = 1e9;
    for (const c of this.cells) {
      const d = Math.hypot(Math.max(c.x - cam.x, 0, cam.x - c.x - c.size), Math.max(c.z - cam.z, 0, cam.z - c.z - c.size));
      c.t.near = Math.min(c.t.near, d);
      if (c.group) {
        c.group.visible = d < far;
        const near = d < 260;
        if (near !== c.cast) {
          c.cast = near;
          for (const m of c.group.children) m.castShadow = near;
        }
        if (d > far + DROP) this._drop(c);
        continue;
      }
      if (d >= far) continue;
      if (!c.t.state) this._load(c.t);
      if (c.t.state === 3) continue;
      if (d < 1200) wait++;
      if (c.t.state !== 2 || (best && best.d < d)) continue;
      if (!this.ready(c.x + c.size / 2, c.z + c.size / 2)) continue;
      best = { c, d };
    }
    if (best) this._build(best.c); // 1 フレームに 1 区画
    for (const t of this.tiles) {
      if (t.state === 2 && t.near > far + DROP + 500) {
        t.data = null;
        t.state = 0;
      }
    }
    return wait;
  }
}

export const cityReader = (base, get) => (name) => get(`${base}city/${name}.bin.gz`, "arrayBuffer").then(gunzip);
