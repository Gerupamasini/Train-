// 地面と草木の描画
import * as THREE from "three";
import { land, natural, noise, realTerrain } from "./ground.js";

const N = 32; // 1 枚の格子の数
const LEAF = 64; // いちばん細かい 1 枚の大きさ (m)
const ROOT = 4096;

const VERT_HEAD = `
attribute vec4 mixw;
varying vec4 vMix;
varying vec3 vWorld;
varying vec2 vTile;
`;
const FRAG_HEAD = `
varying vec4 vMix;
varying vec3 vWorld;
varying vec2 vTile; // 模様の座標。原点から遠くても細かさが落ちないよう、8192 m ごとに 0 へ戻す
uniform sampler2D tForest, tSoil;
uniform vec4 uPortal[8];
uniform vec3 uPortalY[8]; // 高さ、坑内の半幅、手前が高架のとき床版の分だけ下まで抜く深さ
#ifdef PHOTO
uniform sampler2D tPhoto;
uniform vec4 uPhoto; // 左上の x, z、1 / 大きさ、1 画素の大きさ (m)
uniform vec4 uOpen;  // 隣に写真がない辺（西・東・北・南）
#endif
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
// 田畑: 30 m × 90 m ほどの区画と、あぜ・作物の列
vec3 fieldColor(vec2 w, vec3 grass, sampler2D tGrass, out float bank){
  vec2 q = mat2(0.94, 0.34, -0.34, 0.94) * w;
  float block = floor(q.y / 96.0);
  vec2 g = vec2(q.x / 31.0 + h21(vec2(block, 3.0)) , q.y / 96.0);
  vec2 id = floor(g), f = fract(g);
  float r = h21(id + 7.7), v = h21(id + 1.3);
  vec2 e = min(f, 1.0 - f) * vec2(31.0, 96.0);
  float edge = min(e.x, e.y);
  float aa = fwidth(edge) + 0.02;
  float road = 1.0 - smoothstep(1.7, 1.7 + aa, e.y);
  bank = 1.0 - smoothstep(0.55, 0.55 + aa, edge);
  float px = fwidth(q.x);
  float row = 0.5 + 0.5 * sin(q.x * 6.2832 / 0.6);
  row = mix(row, 0.5, smoothstep(0.08, 0.3, px));
  float leaf = dot(texture2D(tGrass, q / 1.7).rgb, vec3(1.0)); // 葉の細かい濃淡
  vec3 rice = mix(vec3(0.105, 0.19, 0.035), vec3(0.17, 0.235, 0.045), v);
  vec3 ripe = mix(vec3(0.34, 0.27, 0.075), vec3(0.28, 0.26, 0.07), v);
  vec3 tilled = vec3(0.105, 0.075, 0.05);
  vec3 c = r < 0.62 ? rice : r < 0.80 ? ripe : r < 0.92 ? rice * vec3(0.7, 0.85, 0.9) : tilled;
  c *= mix(0.8, 1.12, row) * (0.88 + 0.24 * vn(q * 0.35)) * (0.45 + leaf * 0.5);
  c = mix(c, grass * 0.95, bank);
  return mix(c, vec3(0.25, 0.235, 0.2) * (0.85 + 0.3 * vn(q * 3.0)), road * 0.85);
}
`;
const FRAG_COLOR = `
{
  // 坑門の内側にかかる地面を切り抜く
  for (int i = 0; i < 8; i++) {
    vec2 d = vWorld.xz - uPortal[i].xy;
    float a = d.x * uPortal[i].z + d.y * uPortal[i].w, b = abs(-d.x * uPortal[i].w + d.y * uPortal[i].z);
    float up = vWorld.y - uPortalY[i].x;
    if (a < -3.6 || a > 9.0 || b > 5.2 || up < -0.45 - uPortalY[i].z || up > 9.0) continue;
    // 手前は本来の切土より上だけ、壁の厚みの中は全部、奥は坑内だけを抜く
    if (a < 0.0 ? up > (b < 1.55 ? -0.3 : 0.25) - uPortalY[i].z + max(0.0, b - 2.95) * 0.85 : (a < 1.2 || b < uPortalY[i].y)) discard;
  }
  vec2 w = vTile;
  float dist = length(vViewPosition);
  vec3 g1 = texture2D(map, w / 3.1).rgb, g2 = texture2D(map, w.yx / 23.0 + 0.37).rgb;
  float patchy = vn(w / 9.0) * 0.6 + vn(w / 41.0) * 0.4;
  vec3 grass = g1 * mix(vec3(0.9), g2 * 2.6, 0.5) * mix(vec3(0.19, 0.42, 0.10), vec3(0.35, 0.54, 0.15), patchy);
  vec3 soil = texture2D(tSoil, w / 4.0).rgb * vec3(0.95, 0.84, 0.70);
  vec3 floorC = texture2D(tForest, w / 2.3).rgb * vec3(0.62, 0.66, 0.42);
  float crown = vn(w / 7.0) * 0.55 + vn(w / 3.1) * 0.45;
  vec3 canopy = mix(vec3(0.020, 0.043, 0.012), vec3(0.062, 0.105, 0.026), crown * (0.7 + 0.6 * vn(w / 160.0)));
  vec3 forest = mix(floorC, canopy, smoothstep(120.0, 450.0, dist));
  float bank = 0.0;
  vec3 col = mix(grass, forest, vMix.y);
  if (vMix.x > 0.01) col = mix(col, fieldColor(w, grass, map, bank), smoothstep(0.35, 0.65, vMix.x));
  float s = clamp(vMix.z + (g1.g - 0.35) * -0.9 * vMix.z, 0.0, 1.0);
  col = mix(col, soil, smoothstep(0.25, 0.8, s));
  col = mix(col, vec3(0.30, 0.29, 0.275) * (0.8 + 0.4 * vn(w / 11.0)), clamp(-vMix.x, 0.0, 1.0) * (1.0 - s));
  col = mix(col, vec3(0.045, 0.085, 0.095), clamp(vMix.w, 0.0, 1.0));
#ifdef PHOTO
  vec2 q = (vWorld.xz - uPhoto.xy) * uPhoto.z;
  vec4 e4 = vec4(q.x, 1.0 - q.x, q.y, 1.0 - q.y) / (uPhoto.z * 90.0);
  e4 = mix(vec4(1.0), smoothstep(0.0, 1.0, e4), uOpen);
  vec3 ph = texture2D(tPhoto, vec2(q.x, 1.0 - q.y)).rgb;
  ph = pow(max(ph - 0.012, 0.0), vec3(1.18)) * vec3(1.10, 1.03, 0.95); // 空気のかすみを抜く
  // 近くでは、写真の画素より細かい濃淡を足す。木の下は林床にする
  float close = 1.0 - smoothstep(uPhoto.w * 60.0, uPhoto.w * 420.0, dist);
  float green = clamp((ph.g * 2.0 - ph.r - ph.b) * 14.0, 0.0, 1.0);
  float lumG = dot(g1, vec3(0.3333)) * 3.4, lumS = dot(texture2D(tSoil, w / 2.7).rgb, vec3(0.3333)) * 3.2;
  ph *= mix(1.0, mix(0.55 + 0.45 * lumS, 0.25 + 0.75 * lumG, green), close * 0.85);
  ph = mix(ph, floorC * 0.8, vMix.y * (1.0 - smoothstep(60.0, 260.0, dist)) * 0.8);
  float near = smoothstep(0.25, 0.8, s);
  col = mix(col, vec3(dot(col, vec3(0.3333))) * vec3(1.06, 1.0, 0.92), 0.7); // 線路ぎわは砕石まじりの灰色の土
  col = mix(col, mix(ph, col, near), min(min(e4.x, e4.y), min(e4.z, e4.w)));
#endif
  diffuseColor.rgb = col;
}
`;

/** 空中写真のタイル。見えている地面の分だけ読み、古いものから捨てる */
class Photos {
  constructor({ photo, base }, mat, uniforms) {
    this.base = base;
    this.mat = mat;
    this.uniforms = uniforms;
    this.levels = photo.map((L) => {
      const set = new Set(L.tiles.map(([i, j]) => `${i}_${j}`));
      return { size: L.size, map: new Map(L.tiles.map(([i, j]) => [`${i}_${j}`, { size: L.size, i, j, open: [[-1, 0], [1, 0], [0, -1], [0, 1]].map(([a, b]) => (set.has(`${i + a}_${j + b}`) ? 0 : 1)), mat: null, state: 0, used: 0 }])) };
    }).sort((a, b) => a.size - b.size);
    this.biggest = this.levels.at(-1);
    this.max = 110;
    this.frame = 0;
    this.pending = 0;
  }

  /** 地面の 1 枚 n に貼る材質。細かい写真がまだなら粗いもの、写真がなければ null */
  material(n) {
    for (const L of this.levels) {
      if (L.size < n.size) continue;
      const t = L.map.get(`${Math.floor(n.x / L.size)}_${Math.floor(n.z / L.size)}`);
      if (!t) continue;
      t.used = this.frame;
      if (!t.state) this._load(t);
      if (t.state === 2) return t.mat;
    }
    return null;
  }

  /** n より小さい写真のタイルが n の中にあるか（大きな 1 枚のまま描かず、分けるべきか） */
  inside(n) {
    const s = this.biggest.size;
    if (n.size <= s) return false;
    if (n.photo === undefined) {
      n.photo = false;
      for (let i = n.x / s; i < (n.x + n.size) / s; i++) for (let j = n.z / s; j < (n.z + n.size) / s; j++) n.photo ||= this.biggest.map.has(`${i}_${j}`);
    }
    return n.photo;
  }

  _load(t) {
    if (this.pending > 5) return;
    t.state = 1;
    this.pending++;
    new THREE.TextureLoader().load(`${this.base}${t.size}/${t.i}_${t.j}.webp`, (tex) => {
      tex.colorSpace = THREE.SRGBColorSpace;
      tex.anisotropy = 8;
      const m = this.mat.clone();
      const u = { tPhoto: { value: tex }, uPhoto: { value: new THREE.Vector4(t.i * t.size, t.j * t.size, 1 / t.size, t.size / tex.image.width) }, uOpen: { value: new THREE.Vector4(...t.open) } };
      m.defines = { ...m.defines, PHOTO: 1 };
      m.onBeforeCompile = (s) => {
        this.mat.onBeforeCompile(s);
        Object.assign(s.uniforms, u);
      };
      m.customProgramCacheKey = () => "terrain-photo";
      t.mat = m;
      t.tex = tex;
      t.state = 2;
      this.pending--;
    }, undefined, () => {
      t.state = 3; // 読めない写真は、ないものとして扱う
      this.pending--;
    });
  }

  update() {
    this.frame++;
    if (this.frame % 90) return;
    const on = this.levels.flatMap((L) => [...L.map.values()].filter((t) => t.state === 2)).sort((a, b) => a.used - b.used);
    while (on.length > this.max && on[0].used < this.frame - 60) {
      const t = on.shift();
      t.mat.dispose();
      t.tex.dispose();
      t.mat = t.tex = null;
      t.state = 0;
    }
  }
}

class Terrain {
  constructor(scene, ground, tex, real) {
    this.ground = ground;
    this.root = new THREE.Group();
    scene.add(this.root);
    this.nodes = new Map();
    this.portals = { uPortal: { value: Array.from({ length: 8 }, () => new THREE.Vector4(1e7, 1e7, 1, 0)) }, uPortalY: { value: Array.from({ length: 8 }, () => new THREE.Vector3()) } };
    const m = (this.mat = new THREE.MeshStandardMaterial({ map: tex.grass, normalMap: tex.normal, roughness: 0.95, metalness: 0 }));
    m.normalScale.set(0.7, 0.7);
    m.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, { tForest: { value: tex.forest }, tSoil: { value: tex.soil }, ...this.portals });
      s.vertexShader = VERT_HEAD + s.vertexShader.replace("#include <uv_vertex>", `
        vec3 wp = (modelMatrix * vec4(position, 1.0)).xyz;
        vWorld = wp; vMix = mixw;
        vTile = position.xz + mod(modelMatrix[3].xz, 8192.0);
        vMapUv = vTile / 3.1; vNormalMapUv = vMapUv;`);
      s.fragmentShader = FRAG_HEAD + s.fragmentShader.replace("#include <map_fragment>", FRAG_COLOR);
    };
    this.photos = real ? new Photos(real, m, this.portals) : null;
    this.index = this._index();
    this.count = 0;
  }

  _index() {
    // 格子の面と、すき間を隠すすその面
    const idx = [], M = N + 1;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const a = j * M + i, b = a + 1, c = a + M, d = c + 1;
      if ((i + j) & 1) idx.push(a, c, b, b, c, d);
      else idx.push(a, c, d, a, d, b);
    }
    const base = M * M;
    const ring = [];
    for (let i = 0; i < N; i++) ring.push(i);
    for (let j = 0; j < N; j++) ring.push(j * M + N);
    for (let i = N; i > 0; i--) ring.push(N * M + i);
    for (let j = N; j > 0; j--) ring.push(j * M);
    this.ring = ring;
    for (let k = 0; k < ring.length; k++) {
      const q = (k + 1) % ring.length;
      idx.push(ring[k], ring[q], base + k, ring[q], base + q, base + k);
    }
    return new THREE.BufferAttribute(new Uint16Array(idx), 1);
  }

  _build(node) {
    const { x: X, z: Z, size } = node, c = size / N, M = N + 1;
    const W = N + 3, H = (this._h ||= new Float64Array(W * W)), G = this.ground;
    const near = (this._n ||= new Float32Array(W * W)), work = (this._w ||= new Float32Array(W * W)), soil = (this._s ||= new Float32Array(W * W)), roof = (this._r ||= new Float32Array(W * W));
    const o = {};
    let lo = Infinity, hi = -Infinity;
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) {
      const k = j * W + i;
      H[k] = G.height(X + (i - 1) * c, Z + (j - 1) * c, c > 2.5 ? c : 0, o);
      near[k] = o.near;
      soil[k] = o.soil;
      work[k] = o.work;
      roof[k] = o.roof;
    }
    const nv = M * M + this.ring.length;
    const pos = new Float32Array(nv * 3), nor = new Float32Array(nv * 3), mix = new Float32Array(nv * 4);
    for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) {
      const k = (j + 1) * W + i + 1, v = j * M + i;
      const h = H[k];
      if (h < lo) lo = h;
      if (h > hi) hi = h;
      pos[v * 3] = i * c;
      pos[v * 3 + 1] = h;
      pos[v * 3 + 2] = j * c;
      const nx = (H[k - 1] - H[k + 1]) / (2 * c), nz = (H[k - W] - H[k + W]) / (2 * c), l = 1 / Math.sqrt(nx * nx + 1 + nz * nz);
      nor[v * 3] = nx * l;
      nor[v * 3 + 1] = l;
      nor[v * 3 + 2] = nz * l;
      const q = land(X + i * c, Z + j * c), clear = Math.min(1, near[k] / 9);
      const cut = Math.min(1, Math.abs(work[k]) / 1.2);
      const real = q.built !== undefined;
      mix[v * 4] = q.built > 0.5 ? -q.built : q.field * (near[k] < 1000 ? Math.min(1, Math.max(0, near[k] - 3) / 2) * (1 - cut) : 1);
      mix[v * 4 + 1] = q.forest * clear * (1 - cut);
      mix[v * 4 + 2] = soil[k] < 1000 ? Math.max(0, 1 - soil[k] / 1.6) * 0.9 + 0.1 * cut : real ? 0 : Math.max(0, (1 - l) * 1.6 - 0.35);
      mix[v * 4 + 3] = q.water || 0;
    }
    const base = M * M, drop = c * 1.5 + 0.5;
    this.ring.forEach((r, k) => {
      const v = base + k;
      for (let a = 0; a < 3; a++) {
        pos[v * 3 + a] = pos[r * 3 + a];
        nor[v * 3 + a] = nor[r * 3 + a];
      }
      // すき間を隠す垂れ幕。トンネルの中までは下ろさない
      const top = roof[(Math.floor(r / M) + 1) * W + (r % M) + 1] - 0.8, h = pos[v * 3 + 1];
      pos[v * 3 + 1] = Math.max(h - drop, Math.min(h, top));
      for (let a = 0; a < 4; a++) mix[v * 4 + a] = mix[r * 4 + a];
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
    g.setAttribute("mixw", new THREE.BufferAttribute(mix, 4));
    g.setIndex(this.index);
    const mid = (lo + hi) / 2;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(size / 2, mid, size / 2), Math.hypot(size / 2, size / 2, (hi - lo) / 2) + 1);
    if (node.mesh) node.mesh.geometry.dispose();
    else {
      node.mesh = new THREE.Mesh(g, this.mat);
      node.mesh.position.set(X, 0, Z);
      node.mesh.receiveShadow = true;
      node.mesh.updateMatrixWorld();
      node.mesh.matrixAutoUpdate = false;
      node.mesh.visible = false;
      this.root.add(node.mesh);
    }
    node.mesh.geometry = g;
    node.lo = lo;
    node.hi = hi;
    node.stale = false;
  }

  _node(size, i, j) {
    const k = `${size}:${i}:${j}`;
    let n = this.nodes.get(k);
    if (!n) this.nodes.set(k, (n = { k, size, i, j, x: i * size, z: j * size, mesh: null, stale: false, used: 0, lo: 0, hi: 0 }));
    n.used = this.count;
    return n;
  }

  /** 範囲 {x0, x1, z0, z1} の地面を作り直す */
  dirty(b) {
    for (const n of this.nodes.values()) {
      if (n.mesh && n.x < b.x1 && n.x + n.size > b.x0 && n.z < b.z1 && n.z + n.size > b.z0) n.stale = true;
    }
  }

  update(cam, budget = 5, scale = 1) {
    this.count++;
    const todo = [];
    const dist = (n) => {
      const dx = Math.max(n.x - cam.x, 0, cam.x - n.x - n.size), dz = Math.max(n.z - cam.z, 0, cam.z - n.z - n.size);
      const h = n.mesh ? Math.max(0, cam.y - n.hi) : 0;
      return Math.hypot(dx, dz, h);
    };
    for (const m of this.nodes.values()) if (m.mesh) m.mesh.visible = false;
    const visit = (n) => {
      const d = dist(n);
      if (!n.mesh || n.stale) todo.push({ n, d: n.mesh ? d : d - n.size });
      if (n.size > LEAF && (d < n.size * 1.15 * scale || (this.photos?.inside(n) && d < 7000))) {
        const s = n.size / 2;
        const kids = [this._node(s, n.i * 2, n.j * 2), this._node(s, n.i * 2 + 1, n.j * 2), this._node(s, n.i * 2, n.j * 2 + 1), this._node(s, n.i * 2 + 1, n.j * 2 + 1)];
        if (kids.every((q) => q.mesh)) {
          kids.forEach(visit);
          return;
        }
        for (const q of kids) if (!q.mesh) todo.push({ n: q, d: dist(q) });
      }
      if (n.mesh) {
        n.mesh.visible = true;
        if (this.photos) n.mesh.material = this.photos.material(n) || this.mat;
      }
    };
    this.photos?.update();
    const ci = Math.floor(cam.x / ROOT), cj = Math.floor(cam.z / ROOT);
    for (let j = cj - 2; j <= cj + 2; j++) for (let i = ci - 2; i <= ci + 2; i++) visit(this._node(ROOT, i, j));
    todo.sort((a, b) => a.d - b.d);
    const t0 = performance.now(), T = realTerrain();
    for (const t of todo) {
      // 標高をまだ読んでいない場所は、読み終えてから作る
      if (T && !T.ready(t.n.x + t.n.size / 2, t.n.z + t.n.size / 2, t.n.size <= 512)) continue;
      this._build(t.n);
      if (performance.now() - t0 > budget) break;
    }
    if (this.count % 120 === 0) {
      for (const [k, n] of this.nodes) {
        if (this.count - n.used < 600) continue;
        if (n.mesh) {
          n.mesh.geometry.setIndex(null);
          n.mesh.geometry.dispose();
          n.mesh.removeFromParent();
        }
        this.nodes.delete(k);
      }
    }
    // 近い坑門だけを切り抜きの対象にする
    const ps = [...this.ground.portals].sort((a, b) => (a.x - cam.x) ** 2 + (a.z - cam.z) ** 2 - (b.x - cam.x) ** 2 - (b.z - cam.z) ** 2).slice(0, 8);
    for (let i = 0; i < 8; i++) {
      const p = ps[i];
      if (p) this.portals.uPortal.value[i].set(p.x, p.z, Math.cos(p.th), Math.sin(p.th));
      else this.portals.uPortal.value[i].set(1e7, 1e7, 1, 0);
      if (p) this.portals.uPortalY.value[i].set(p.y, p.half, p.floor);
    }
    return todo.length + (this.photos?.pending || 0) * 2;
  }
}

// ---- 樹木 -------------------------------------------------------------------

const TREE_CELL = 192, SPACING = 5.6;
const hash = (i, j, k) => {
  let h = (i * 374761393 + j * 668265263 + k * 2147483647) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};

/** 葉の材質: 法線を上に寄せ、裏表で明るさを変えない（葉の束をひとかたまりに見せる） */
function leafy(m, { up = 0.75, alpha = 0.4, tint = null, head = "", body = "" } = {}) {
  m.side = THREE.DoubleSide;
  m.alphaTest = alpha;
  m.alphaToCoverage = true;
  m.envMapIntensity = 0.7;
  if (tint) m.color.setRGB(...tint);
  if (m.map) m.map.anisotropy = 4;
  m.customProgramCacheKey = () => `leafy${up}${head}`;
  const prev = m.onBeforeCompile;
  m.onBeforeCompile = (s, r) => {
    prev?.call(m, s, r);
    s.vertexShader = head + s.vertexShader
      .replace("#include <beginnormal_vertex>", `vec3 objectNormal = normalize(mix(normal, vec3(position.x * 0.12, 1.0, position.z * 0.12), ${up.toFixed(2)}));`)
      .replace("#include <begin_vertex>", `#include <begin_vertex>\n${body}`);
    s.fragmentShader = s.fragmentShader.replace("#include <normal_fragment_begin>", "#include <normal_fragment_begin>\nnormal = normalize(vNormal); nonPerturbedNormal = normal;");
  };
  return m;
}

class Trees {
  /** kits: [{full: 材質ごとの部品, far: 同, share: 混ぜる割合}] */
  constructor(scene, ground, kits, grass) {
    this.ground = ground;
    this.kits = kits;
    this.root = new THREE.Group();
    scene.add(this.root);
    this.close = new THREE.Group(); // 近くの木と草。原点から遠くても揺れないよう、カメラの近くを原点にして並べる
    scene.add(this.close);
    this.cells = new Map();
    this.near = 95;
    this.far = 1300;
    this.eye = { value: new THREE.Vector3() };
    this.uNear = { value: this.near };
    this.last = new THREE.Vector3(1e9, 0, 0);
    this.lastG = new THREE.Vector3(1e9, 0, 0);
    this.m = new THREE.Matrix4();
    this.maxNear = 2600;
    for (const k of kits) {
      k.farMats = k.far.map((p) => {
        const m = p.mat.clone();
        m.onBeforeCompile = (q) => {
          q.uniforms.uEye = this.eye;
          q.uniforms.uNear = this.uNear;
        };
        // 近くは詳細な木に任せる
        return leafy(m, {
          up: 0.96, alpha: 0.35, tint: k.tint, head: "uniform vec3 uEye; uniform float uNear;\n",
          body: "vec3 tc = (modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0)).xyz; if (distance(tc.xz, uEye.xz) < uNear) transformed = vec3(0.0);",
        });
      });
      k.live = k.full.map((p) => {
        const mat = p.mat;
        if (mat.alphaTest) leafy(mat, { up: 0.6 });
        const im = new THREE.InstancedMesh(p.geometry, mat, this.maxNear);
        im.count = 0;
        im.castShadow = im.receiveShadow = true;
        im.frustumCulled = false;
        this.close.add(im);
        return im;
      });
    }
    this.grass = grass.map((p) => {
      const im = new THREE.InstancedMesh(p.geometry, leafy(p.mat, { up: 0.95, tint: [0.62, 0.74, 0.5] }), 6000);
      im.count = 0;
      im.receiveShadow = true;
      im.frustumCulled = false;
      this.close.add(im);
      return im;
    });
    this.grassOn = true;
  }

  dirty(b) {
    for (const [k, c] of this.cells) {
      if (c.x < b.x1 && c.x + TREE_CELL > b.x0 && c.z < b.z1 && c.z + TREE_CELL > b.z0) {
        this._drop(c);
        this.cells.delete(k);
      }
    }
    this.last.x = this.lastG.x = 1e9;
  }

  _drop(c) {
    for (const m of c.meshes) {
      m.removeFromParent();
      m.dispose();
    }
  }

  _cell(i, j) {
    const c = { x: i * TREE_CELL, z: j * TREE_CELL, list: [], meshes: [] };
    const n = Math.floor(TREE_CELL / SPACING), o = {};
    for (let b = 0; b < n; b++) for (let a = 0; a < n; a++) {
      const I = i * n + a, J = j * n + b;
      const x = c.x + (a + 0.15 + 0.7 * hash(I, J, 1)) * SPACING, z = c.z + (b + 0.15 + 0.7 * hash(I, J, 2)) * SPACING;
      const f = land(x, z).forest;
      if (hash(I, J, 3) > f * 0.92) continue;
      const y = this.ground.height(x, z, 0, o);
      if (o.near < 5.5 || Math.abs(o.work) > 0.6) continue;
      // 植林地（スギ）と雑木林が、まとまって入れ替わる
      const t = noise(x / 150 + 40, z / 150) + (hash(I, J, 4) - 0.5) * 0.35 > -0.05 ? 0 : 1;
      const s = 0.68 + 0.55 * hash(I, J, 5);
      c.list.push([x, y - 0.1, z, s, hash(I, J, 6) * 6.283, t, 0.75 + 0.45 * hash(I, J, 7)]);
    }
    this.kits.forEach((k, t) => {
      const l = c.list.filter((q) => q[5] === t);
      if (!l.length) return;
      const col = new THREE.Color();
      k.far.forEach((p, pi) => {
        const im = new THREE.InstancedMesh(p.geometry, k.farMats[pi], l.length);
        l.forEach((q, i2) => {
          im.setMatrixAt(i2, this._mat(q, c.x, c.z));
          im.setColorAt(i2, col.setRGB(q[6], q[6] * 0.98, q[6] * 0.92));
        });
        im.position.set(c.x, 0, c.z);
        im.updateMatrixWorld();
        im.matrixAutoUpdate = false;
        im.computeBoundingSphere();
        this.root.add(im);
        c.meshes.push(im);
      });
    });
    return c;
  }

  _mat(q, ox = 0, oz = 0) {
    const c = Math.cos(q[4]) * q[3], s = Math.sin(q[4]) * q[3];
    return this.m.set(c, 0, s, q[0] - ox, 0, q[3], 0, q[1], -s, 0, c, q[2] - oz, 0, 0, 0, 1);
  }

  update(cam, budget, speed = 0) {
    this.eye.value.copy(cam);
    this.uNear.value = this.near;
    const R = this.far, i0 = Math.floor((cam.x - R) / TREE_CELL), i1 = Math.floor((cam.x + R) / TREE_CELL);
    const j0 = Math.floor((cam.z - R) / TREE_CELL), j1 = Math.floor((cam.z + R) / TREE_CELL);
    const todo = [], T = realTerrain();
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      if (T && !this.cells.has(`${i}:${j}`) && !T.ready((i + 0.5) * TREE_CELL, (j + 0.5) * TREE_CELL)) continue;
      const d = Math.hypot((i + 0.5) * TREE_CELL - cam.x, (j + 0.5) * TREE_CELL - cam.z);
      if (d < R + 60 && !this.cells.has(`${i}:${j}`)) todo.push({ i, j, d });
    }
    todo.sort((a, b) => a.d - b.d);
    const t0 = performance.now();
    let built = false;
    for (const t of todo) {
      this.cells.set(`${t.i}:${t.j}`, this._cell(t.i, t.j));
      built ||= t.d < 300;
      if (performance.now() - t0 > budget) break;
    }
    for (const [k, c] of this.cells) {
      if (Math.hypot(c.x + 96 - cam.x, c.z + 96 - cam.z) > R + 500) {
        this._drop(c);
        this.cells.delete(k);
      }
    }
    const O = this.close.position, ox = Math.round(cam.x / 512) * 512, oz = Math.round(cam.z / 512) * 512;
    if (O.x !== ox || O.z !== oz) {
      O.set(ox, 0, oz);
      this.last.x = this.lastG.x = 1e9;
    }
    if (built || Math.hypot(cam.x - this.last.x, cam.z - this.last.z) > 6) {
      this.last.copy(cam);
      const n = this.kits.map(() => 0), col = new THREE.Color();
      const lim = (this.near + 4) ** 2;
      for (const c of this.cells.values()) {
        const dx = Math.max(c.x - cam.x, 0, cam.x - c.x - TREE_CELL), dz = Math.max(c.z - cam.z, 0, cam.z - c.z - TREE_CELL);
        if (dx * dx + dz * dz > lim) continue;
        for (const q of c.list) {
          if ((q[0] - cam.x) ** 2 + (q[2] - cam.z) ** 2 > lim || n[q[5]] >= this.maxNear) continue;
          const m = this._mat(q, ox, oz), i = n[q[5]]++;
          for (const im of this.kits[q[5]].live) {
            im.setMatrixAt(i, m);
            im.setColorAt(i, col.setScalar(q[6]));
          }
        }
      }
      this.kits.forEach((k, t) => k.live.forEach((im) => {
        im.count = n[t];
        im.instanceMatrix.needsUpdate = true;
        if (im.instanceColor) im.instanceColor.needsUpdate = true;
      }));
    }
    const G = this.grass;
    if (!this.grassOn || speed > 40) G.forEach((im) => (im.count = 0));
    else if (built || Math.hypot(cam.x - this.lastG.x, cam.z - this.lastG.z) > 5) {
      this.lastG.copy(cam);
      let n = 0;
      const S = 0.95, r = 34, o = {}, real = realTerrain();
      const low = cam.y - this.ground.height(cam.x, cam.z) < 40;
      for (let j = Math.floor((cam.z - r) / S); low && j * S < cam.z + r; j++) for (let i = Math.floor((cam.x - r) / S); i * S < cam.x + r; i++) {
        const x = (i + hash(i, j, 11)) * S, z = (j + hash(i, j, 12)) * S;
        if ((x - cam.x) ** 2 + (z - cam.z) ** 2 > r * r || n >= 6000) continue;
        const h = hash(i, j, 13);
        if (real && land(x, z).built > 0.2) continue;
        if (h > 0.4 + 0.55 * noise(x / 6, z / 6)) continue;
        const y = this.ground.height(x, z, 0, o);
        if (o.near < 0.5 || (o.near >= 1000 && land(x, z).field > 0.4)) continue;
        const m = this._mat([x, y - 0.02, z, 0.55 + 0.7 * hash(i, j, 14), h * 40], ox, oz);
        for (const im of G) im.setMatrixAt(n, m);
        n++;
      }
      for (const im of G) {
        im.count = n;
        im.instanceMatrix.needsUpdate = true;
      }
    }
    return todo.length;
  }
}

export class LandView {
  /** real: 実在の路線の写真 {photo, base}（架空の路線では null） */
  constructor(scene, ground, { textures, trees, grass, real = null }) {
    this.terrain = new Terrain(scene, ground, textures, real);
    this.trees = new Trees(scene, ground, trees, grass);
  }

  dirty(b) {
    this.terrain.dirty(b);
    this.trees.dirty(b);
  }

  update(cam, budget, speed) {
    const a = this.terrain.update(cam, budget);
    const b = this.trees.update(cam, budget * 0.6, speed);
    return a + b;
  }
}

export { natural };
