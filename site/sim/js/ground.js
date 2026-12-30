// 地面の高さ（描画に依存しない）
//
// 自然の起伏はノイズの式で決め、線路の近くだけ施工基面に合わせて切土・盛土にする。
// 地面から高く離れたところは高架橋、深いところはトンネルにする（structure）。
import { clamp } from "./curve.js";
import { KINDS } from "./network.js";

/** レール面から施工基面までの深さ (m)。Blender 側（blender/track/spec.py）の formation と同じ */
export const FORMATION = { narrow: 0.607, standard: 0.634, slab: 0.634 };
export const PLATFORM_EDGE = { narrow: 1.5, standard: 1.76, slab: 1.76 };
export const PLATFORM_TOP = { narrow: 0.92, standard: 1.25, slab: 1.25 };
export const PLATFORM_WIDTH = 4.6;

// ---- ノイズ -----------------------------------------------------------------

const P = new Uint8Array(512);
{
  let s = 20240713;
  const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  const p = Array.from({ length: 256 }, (_, i) => i);
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [p[i], p[j]] = [p[j], p[i]];
  }
  for (let i = 0; i < 512; i++) P[i] = p[i & 255];
}
const GX = new Float64Array(16), GZ = new Float64Array(16);
for (let i = 0; i < 16; i++) {
  GX[i] = Math.cos((i / 16) * Math.PI * 2);
  GZ[i] = Math.sin((i / 16) * Math.PI * 2);
}

/** 勾配ノイズ（およそ -1〜1） */
export function noise(x, z) {
  const ix = Math.floor(x), iz = Math.floor(z);
  const fx = x - ix, fz = z - iz;
  const u = fx * fx * fx * (fx * (fx * 6 - 15) + 10), v = fz * fz * fz * (fz * (fz * 6 - 15) + 10);
  const a = P[(ix & 255)] , b = P[(ix + 1) & 255];
  const h00 = P[a + (iz & 255)] & 15, h10 = P[b + (iz & 255)] & 15, h01 = P[a + ((iz + 1) & 255)] & 15, h11 = P[b + ((iz + 1) & 255)] & 15;
  const n00 = GX[h00] * fx + GZ[h00] * fz, n10 = GX[h10] * (fx - 1) + GZ[h10] * fz;
  const n01 = GX[h01] * fx + GZ[h01] * (fz - 1), n11 = GX[h11] * (fx - 1) + GZ[h11] * (fz - 1);
  const p = n00 + (n10 - n00) * u, q = n01 + (n11 - n01) * u;
  return (p + (q - p) * v) * 1.5;
}
export const smooth = (a, b, x) => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

/** 山がちの度合い（0: 平野、1: 山） */
function hilly(x, z) {
  const r = Math.hypot(x, z * 1.15);
  const n = noise(x / 2700 + 3.1, z / 2700 - 7.7) + 0.45 * noise(x / 1100 - 11.3, z / 1100 + 5.9);
  return smooth(0.08, 0.72, n * 0.95 + clamp((r - 1500) / 9000, -0.2, 0.2));
}

// 実在の路線では、標高データ（terrain.js の RealTerrain）に差し替える
let real = null;
export const setTerrain = (t) => (real = t);
export const realTerrain = () => real;

/** 自然の地面の高さ (m) */
export function natural(x, z) {
  if (real) return real.height(x, z);
  let h = 5 * noise(x / 1300 + 0.7, z / 1300 + 2.3) + 1.1 * noise(x / 310, z / 310 + 9.1);
  const m = hilly(x, z);
  if (m > 0.001) {
    const r1 = 1 - Math.abs(noise(x / 820 + 4.2, z / 820 + 1.7)), r2 = 1 - Math.abs(noise(x / 370 - 2.9, z / 370 + 8.8));
    h += m * (30 + 150 * r1 * r1 * m + 46 * r2 * r1 + 12 * noise(x / 120, z / 120));
  }
  return h;
}

/** 土地の使われ方: field（田畑）と forest（森）の濃さ 0〜1 */
export function land(x, z) {
  if (real) return real.land(x, z);
  const m = hilly(x, z);
  const f = noise(x / 520 + 21.4, z / 520 - 3.6), g = noise(x / 170 - 8.8, z / 170 + 17.2);
  const field = (1 - smooth(0.004, 0.03, m)) * smooth(-0.32, -0.2, f + 0.12 * g);
  const forest = Math.max(smooth(0.03, 0.12, m + 0.04 * g), (1 - field) * smooth(0.2, 0.4, g + 0.25 * f));
  return { field, forest };
}

// ---- 構造物の判定 -----------------------------------------------------------

/**
 * 線路 e を、地面との高さの差から earth / viaduct / tunnel の区間 [{s0, s1, type}] に分ける。
 * e.structure が [[s0, s1, 種類], ...] なら、その区切りをそのまま使う。このときだけ使う種類:
 *   deck  高架橋・橋。形は路線の専用モデルが持つので、ここでは描かない
 *   box   トンネル。覆工と坑門は専用モデルが持つ
 * 4 つめの値が真なら、その区間の架線柱も専用モデルが持つ（電線だけをここで張る）。
 */
export function structures(e) {
  if (e._st && e._stRev === e.rev) return e._st;
  if (Array.isArray(e.structure)) {
    e._st = e.structure.map(([s0, s1, type, bare]) => ({ s0, s1: Math.min(s1, e.length), type, bare: Boolean(bare) }));
    e._st.at(-1).s1 = e.length;
    e._stRev = e.rev;
    return e._st;
  }
  const F = FORMATION[e.kind], off = e.pair ? (e.pair * KINDS[e.kind].spacing) / 2 : 0;
  const up = e.kind === "narrow" ? 7 : 4.2, down = e.pair ? 10 : 9;
  const o = {};
  // 複線は 2 線の中間で調べる（両方の線路で同じ結果になるように）
  const gap = (s) => {
    e.path.at(s, o);
    const x = o.x - Math.sin(o.th) * off, z = o.z + Math.cos(o.th) * off;
    return o.y - natural(x, z);
  };
  const kind = (d) => (d - F > up ? "viaduct" : d < -down ? "tunnel" : "earth");
  const limit = (t) => (t === "viaduct" ? up + F : -down);
  const out = [];
  const n = Math.max(2, Math.ceil(e.length / 6));
  let prev = gap(0), last = { s0: 0, s1: 0, type: e.structure === "auto" ? kind(prev) : e.structure };
  out.push(last);
  for (let i = 1; i <= n && e.structure === "auto"; i++) {
    const s = (e.length * i) / n, d = gap(s), t = kind(d);
    if (t !== last.type) {
      let a = (e.length * (i - 1)) / n, b = s;
      const L = limit(t === "earth" ? last.type : t), sg = Math.sign(prev - L) || 1;
      for (let k = 0; k < 14; k++) {
        const m = (a + b) / 2;
        if (Math.sign(gap(m) - L) === sg) a = m;
        else b = m;
      }
      last.s1 = b;
      last = { s0: b, s1: b, type: t };
      out.push(last);
    }
    prev = d;
  }
  last.s1 = e.length;
  // 短い区間をならす。高架に挟まれた短い盛土は高架に、短い高架・トンネルは盛土・切土に
  const fix = (test, to) => {
    for (let i = 0; i < out.length; i++) {
      const q = out[i];
      if (!test(q, out[i - 1], out[i + 1])) continue;
      q.type = to(q, out[i - 1]);
    }
    for (let i = 1; i < out.length; ) {
      if (out[i].type === out[i - 1].type) {
        out[i - 1].s1 = out[i].s1;
        out.splice(i, 1);
      } else i++;
    }
  };
  fix((q, a, b) => q.type === "earth" && q.s1 - q.s0 < 80 && a?.type === "viaduct" && b?.type === "viaduct", () => "viaduct");
  fix((q, a, b) => a && b && ((q.type === "viaduct" && q.s1 - q.s0 < 40) || (q.type === "tunnel" && q.s1 - q.s0 < 60)), () => "earth");
  e._st = out;
  e._stRev = e.rev;
  return out;
}

export const structureAt = (e, s) => structures(e).find((q) => s <= q.s1) || structures(e).at(-1);
export const inTunnel = (type) => type === "tunnel" || type === "box";

// ---- 線路の近くの造成 --------------------------------------------------------

const CELL = 64, REACH = 46, STEP = 8;
const CUT = 0.85, FILL = 1 / 1.5; // のり面の勾配（高さ / 水平）
const key = (i, j) => i * 73856093 + j;

/** a〜b を step (m) ごとに分ける。粗い区切りでは、両端の 40 m だけを STEP ごとにする */
function marks(a, b, step) {
  const out = [a], put = (to, h) => {
    const p = out[out.length - 1], n = Math.max(1, Math.ceil((to - p) / h));
    for (let i = 1; i <= n; i++) out.push(p + ((to - p) * i) / n);
  };
  if (step > STEP && b - a > 160) {
    put(a + 40, STEP);
    put(b - 40, step);
    put(b, STEP);
  } else put(b, step > STEP ? STEP : step);
  return out;
}

export class Ground {
  constructor() {
    this.cells = new Map();
    this.portals = [];
  }

  /** 線路網から造成の表を作り直す */
  rebuild(net) {
    this.cells = new Map();
    this.portals = [];
    const p = {}, q = {};
    for (const e of net.edges.values()) {
      const F = FORMATION[e.kind], st = structures(e), W = 2.95;
      for (let i = 0; i < st.length; i++) {
        const { s0, s1, type } = st[i];
        // 区切りは、地面を削る盛土・切土では細かく、高架とトンネルでは粗く（端のそばは細かく）
        const cut = marks(s0, s1, type === "earth" ? STEP : Array.isArray(e.structure) && e.length > 3000 ? (inTunnel(type) ? 64 : 24) : STEP), n = cut.length - 1;
        for (let k = 0; k < n; k++) {
          const a = cut[k], b = cut[k + 1];
          e.path.at(a, p);
          e.path.at(b, q);
          let wl = W, wr = W;
          for (const s of net.stationsOn(e)) {
            if (b < s.s - s.len / 2 - 1 || a > s.s + s.len / 2 + 1) continue;
            const w = PLATFORM_EDGE[e.kind] + PLATFORM_WIDTH + 1.2;
            if (s.side > 0) wr = w;
            else wl = w;
          }
          // 区間の端: 坑口の側は閉じ、ほかは半円で広げる
          const c0 = k === 0 && inTunnel(st[i - 1]?.type), c1 = k === n - 1 && inTunnel(st[i + 1]?.type);
          this._insert({ x0: p.x, z0: p.z, y0: p.y - F, x1: q.x, z1: q.z, y1: q.y - F, wl, wr, type, c0, c1, top: (e.pair ? 7.1 : 6.3) + F });
        }
        if (inTunnel(type)) {
          for (const [s, d, next] of [[s0, 1, st[i - 1]], [s1, -1, st[i + 1]]]) {
            if (s < 0.01 || s > e.length - 0.01) continue;
            e.path.at(s, p);
            this.portals.push({ x: p.x, y: p.y, z: p.z, th: d > 0 ? p.th : p.th + Math.PI, half: e.pair ? 2.7 : 2.6, floor: next && next.type !== "earth" ? 1.2 : 0, edge: e.id });
          }
        }
      }
    }
  }

  _insert(g) {
    g.dx = g.x1 - g.x0;
    g.dz = g.z1 - g.z0;
    g.l2 = g.dx * g.dx + g.dz * g.dz || 1e-9;
    g.l = Math.sqrt(g.l2);
    const i0 = Math.floor((Math.min(g.x0, g.x1) - REACH) / CELL), i1 = Math.floor((Math.max(g.x0, g.x1) + REACH) / CELL);
    const j0 = Math.floor((Math.min(g.z0, g.z1) - REACH) / CELL), j1 = Math.floor((Math.max(g.z0, g.z1) + REACH) / CELL);
    for (let i = i0; i <= i1; i++) {
      for (let j = j0; j <= j1; j++) {
        const k = key(i, j);
        const c = this.cells.get(k);
        if (c) c.push(g);
        else this.cells.set(k, [g]);
      }
    }
  }

  /**
   * 地面の高さ。cell は描画の格子の大きさで、粗い格子でも線路が埋もれないように余裕を取る。
   * out を渡すと、out.near（施工基面の端からの距離）・out.work（切り盛りした高さ）・out.roof（トンネルを覆う高さ）も返す。
   */
  height(x, z, cell = 0, out = null) {
    const h = natural(x, z);
    const list = this.cells.get(key(Math.floor(x / CELL), Math.floor(z / CELL)));
    if (!list) {
      if (out) {
        out.near = out.soil = 1e3;
        out.work = 0;
        out.roof = -1e9;
      }
      return h;
    }
    let lo = -1e9, hi = 1e9, near = 1e3, bare = 1e3, roof = -1e9;
    for (let i = 0; i < list.length; i++) {
      const g = list[i];
      const px = x - g.x0, pz = z - g.z0;
      const t = (px * g.dx + pz * g.dz) / g.l2;
      const side = (pz * g.dx - px * g.dz) / g.l; // 右が正
      const over = t < 0 ? -t * g.l : t > 1 ? (t - 1) * g.l : 0;
      const u = t < 0 ? 0 : t > 1 ? 1 : t;
      const y = g.y0 + (g.y1 - g.y0) * u;
      const w = side > 0 ? g.wr : g.wl;
      const lat = Math.abs(side) - w;
      const d = over > 0 ? Math.hypot(over, Math.max(0, lat)) : Math.max(0, lat);
      if (g.type === "earth") {
        near = Math.min(near, d);
        if ((t < 0 && g.c0) || (t > 1 && g.c1)) {
          // 坑口の裏: 坑門の壁の後ろは山のまま、両わきは急なのり面で戻す
          hi = Math.min(hi, Math.abs(side) < 5 ? y + 9.2 + over : y + Math.max(0, lat) * CUT + over * 1.3);
          continue;
        }
        const e = Math.max(0, d - cell * 1.25);
        hi = Math.min(hi, y - 0.03 - cell * 0.05 + e * CUT);
        lo = Math.max(lo, y - 0.03 - cell * 0.05 - d * FILL);
      } else if (g.type === "viaduct" || g.type === "deck") {
        if (over === 0) {
          if (g.type === "deck") bare = Math.min(bare, d);
          else near = Math.min(near, d);
        }
        hi = Math.min(hi, y - 1.9 - cell * 0.05 + Math.max(0, d - cell * 0.5) * CUT);
      } else if (over === 0) {
        roof = Math.max(roof, y + g.top + 1 - Math.max(0, Math.abs(side) - 3.5 - cell * 1.25) * 0.9); // 土かぶりが薄くても、粗い格子が坑内に入らない幅
        lo = Math.max(lo, roof);
      }
    }
    const r = Math.max(lo, Math.min(hi, h));
    if (out) {
      out.near = Math.min(near, bare);
      out.soil = near; // 専用モデルの高架橋の下は、土をむき出しにしない
      out.work = r - h;
      out.roof = roof;
    }
    return r;
  }

  /** 線路の施工基面からの距離（離れていれば 1000） */
  near(x, z) {
    this.height(x, z, 0, tmp);
    return tmp.near;
  }

  /** 視線と地面の交点。ox.. は始点、dx.. は単位ベクトル */
  raycast(ox, oy, oz, dx, dy, dz, max = 8000) {
    let t = 0, prev = 0;
    for (let i = 0; i < 400 && t < max; i++) {
      const h = oy + dy * t - this.height(ox + dx * t, oz + dz * t);
      if (h < 0) {
        let a = prev, b = t;
        for (let k = 0; k < 24; k++) {
          const m = (a + b) / 2;
          if (oy + dy * m - this.height(ox + dx * m, oz + dz * m) < 0) b = m;
          else a = m;
        }
        return { x: ox + dx * b, y: oy + dy * b, z: oz + dz * b, t: b };
      }
      prev = t;
      t += Math.max(0.4, h * 0.5);
    }
    return null;
  }
}
const tmp = {};
