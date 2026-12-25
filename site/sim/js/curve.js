// 線形の計算（描画に依存しない）
//
// 平面線形は「曲率が距離に比例して変わる区間」の列 [{L, k0, k1}] で表します。
//   直線 = k0 = k1 = 0 / 円曲線 = k0 = k1 / 緩和曲線（クロソイド） = k0 ≠ k1
// どこで切っても同じ形式のまま分けられるので、分岐を入れても形が変わりません。
//
// 座標は three.js と同じ: x 東、y 上、z 南。方位 th のときの進行方向は (cos th, sin th)（x, z 平面）。
// 曲率が正なら右カーブ（右手は (-sin th, cos th)）。

export const G = 9.80665;
const TAU = Math.PI * 2;

export const wrap = (a) => a - TAU * Math.round(a / TAU);
export const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

/** 区間の先頭から u 進んだところの方位の変化 */
const turn = (g, u) => g.k0 * u + ((g.k1 - g.k0) * u * u) / (2 * g.L);

// 5 点の Gauss-Legendre 積分
const GX = [0, 0.5384693101056831, -0.5384693101056831, 0.906179845938664, -0.906179845938664];
const GW = [0.5688888888888889, 0.47862867049936647, 0.47862867049936647, 0.23692688505618908, 0.23692688505618908];

/** 区間 g の u0 から u1 までの移動量（区間の先頭の方位を th0 とする） */
function advance(g, th0, u0, u1, out) {
  const h = (u1 - u0) / 2, c = (u1 + u0) / 2;
  let x = 0, z = 0;
  for (let i = 0; i < 5; i++) {
    const t = th0 + turn(g, c + h * GX[i]);
    x += GW[i] * Math.cos(t);
    z += GW[i] * Math.sin(t);
  }
  out.x = x * h;
  out.z = z * h;
  return out;
}

export const totalLength = (segs) => segs.reduce((a, g) => a + g.L, 0);
export const totalTurn = (segs) => segs.reduce((a, g) => a + ((g.k0 + g.k1) / 2) * g.L, 0);
export const maxCurvature = (segs) => segs.reduce((a, g) => Math.max(a, Math.abs(g.k0), Math.abs(g.k1)), 0);

/** 始点の姿勢から区間の列をたどった終点の姿勢 */
export function endPose(p, segs) {
  let { x, z, th } = p;
  const d = { x: 0, z: 0 };
  for (const g of segs) {
    // 解法の途中で出る極端な形（何十周もする渦巻き）は計算しない
    if (!(Math.max(Math.abs(g.k0), Math.abs(g.k1)) * g.L < 40)) return { x: Infinity, z: Infinity, th: Infinity };
    const n = Math.max(1, Math.ceil((Math.max(Math.abs(g.k0), Math.abs(g.k1)) * g.L) / 0.5));
    for (let i = 0; i < n; i++) {
      advance(g, th, (g.L * i) / n, (g.L * (i + 1)) / n, d);
      x += d.x;
      z += d.z;
    }
    th += turn(g, g.L);
  }
  return { x, z, th };
}

/** 逆向きにたどる区間の列（左右の曲がりも反転する） */
export const reverseSegs = (segs) => segs.map((g) => ({ L: g.L, k0: -g.k1, k1: -g.k0 })).reverse();

/** s で 2 つに分ける */
export function splitSegs(segs, s) {
  const a = [], b = [];
  let left = s;
  for (const g of segs) {
    if (left >= g.L - 1e-9) {
      a.push({ ...g });
      left -= g.L;
    } else if (left <= 1e-9) {
      b.push({ ...g });
    } else {
      const k = g.k0 + ((g.k1 - g.k0) * left) / g.L;
      a.push({ L: left, k0: g.k0, k1: k });
      b.push({ L: g.L - left, k0: k, k1: g.k1 });
      left = 0;
    }
  }
  return [a, b];
}

/** 右へ off だけ離れた平行な線形。直線と円曲線は正確。緩和曲線は 6 つに分けて近似する（誤差は数 mm） */
export function offsetSegs(segs, off) {
  return segs.flatMap((g) => {
    const n = Math.abs(g.k1 - g.k0) > 1e-9 ? 6 : 1;
    return Array.from({ length: n }, (_, i) => {
      const ka = g.k0 + ((g.k1 - g.k0) * i) / n, kb = g.k0 + ((g.k1 - g.k0) * (i + 1)) / n;
      const a = 1 - ka * off, b = 1 - kb * off;
      if (a <= 0.05 || b <= 0.05) return null;
      // 長さは正確に求まる。向きの変化も元と一致するように、曲率をわずかに直す
      const l = g.L / n, L = l * (1 - ((ka + kb) / 2) * off), mean = (ka / a + kb / b) / 2;
      const f = Math.abs(mean) > 1e-12 ? (((ka + kb) / 2) * l) / (mean * L) : 1;
      return { L, k0: (ka / a) * f, k1: (kb / b) * f };
    });
  });
}

// ---- 曲線の設計 -------------------------------------------------------------

/** 緩和曲線つきの曲線 1 つ: 緩和 l0 → 円（曲率 k）→ 緩和 l1、全長 L */
export function bend(k, L, l0, l1) {
  const out = [];
  if (l0 > 0.01) out.push({ L: l0, k0: 0, k1: k });
  out.push({ L: Math.max(0.01, L - l0 - l1), k0: k, k1: k });
  if (l1 > 0.01) out.push({ L: l1, k0: k, k1: 0 });
  return out;
}

const NO_EASE = () => 0;

/** ニュートン法（数値微分）。f は残差の配列を返す */
function newton(f, x, { iter = 40, tol = 1e-7, scale }) {
  const n = x.length;
  let r = f(x);
  let e = Math.hypot(...r);
  if (!Number.isFinite(e)) return null;
  for (let it = 0; it < iter && e > tol; it++) {
    const J = Array.from({ length: n }, () => new Array(n + 1));
    for (let j = 0; j < n; j++) {
      const h = scale[j] * 1e-5;
      const xx = x.slice();
      xx[j] += h;
      const rr = f(xx);
      for (let i = 0; i < n; i++) J[i][j] = (rr[i] - r[i]) / h;
    }
    for (let i = 0; i < n; i++) J[i][n] = -r[i];
    if (J.some((row) => row.some((v) => !Number.isFinite(v)))) return null;
    const d = solve(J);
    if (!d) return null;
    let t = 1, ok = false;
    for (let k = 0; k < 14; k++, t /= 2) {
      const xx = x.map((v, j) => v + t * d[j]);
      const rr = f(xx);
      const ee = Math.hypot(...rr);
      if (Number.isFinite(ee) && ee < e) {
        x = xx;
        r = rr;
        e = ee;
        ok = true;
        break;
      }
    }
    if (!ok) break;
  }
  return e < 1e-3 ? x : null;
}

function solve(M) {
  const n = M.length;
  for (let c = 0; c < n; c++) {
    let p = c;
    for (let r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
    if (Math.abs(M[p][c]) < 1e-14) return null;
    [M[c], M[p]] = [M[p], M[c]];
    for (let r = 0; r < n; r++) {
      if (r === c) continue;
      const f = M[r][c] / M[c][c];
      for (let k = c; k <= n; k++) M[r][k] -= f * M[c][k];
    }
  }
  return M.map((row, i) => row[n] / row[i]);
}

/**
 * 点 p0（方位つき）から点 q へ、曲線 1 つで結ぶ。終点の方位は成り行き。
 * ease(k): 曲率 k に必要な緩和曲線の長さ。easeStart / easeEnd で端ごとに省ける（分岐器は緩和なし）。
 */
export function curveTo(p0, q, { ease = NO_EASE, easeStart = true, easeEnd = true } = {}) {
  const dx = q.x - p0.x, dz = q.z - p0.z;
  const c = Math.hypot(dx, dz);
  if (c < 1) return null;
  const a = wrap(Math.atan2(dz, dx) - p0.th);
  if (Math.abs(a) < 1e-4 || Math.abs(c * Math.sin(a)) < 0.02) return a < 1 && a > -1 ? [{ L: c, k0: 0, k1: 0 }] : null;
  if (Math.abs(a) > 1.75) return null; // 後ろ向き
  const make = (k, L) => {
    const l = Math.min(ease(Math.abs(k)), L * 0.32);
    return bend(k, L, easeStart ? l : 0, easeEnd ? l : 0);
  };
  const k0 = (2 * Math.sin(a)) / c, L0 = (2 * a) / k0;
  const f = ([k, L]) => {
    if (L <= 0) return [1e6, 1e6];
    const e = endPose(p0, make(k, L));
    return [e.x - q.x, e.z - q.z];
  };
  const s = newton(f, [k0, L0], { scale: [Math.abs(k0) + 1e-5, L0], tol: 1e-6 });
  return s ? make(s[0], s[1]) : [{ L: L0, k0, k1: k0 }];
}

/** 半径 R で曲げてから、直線で点 q へ向かう */
export function bendThenLine(p0, q, R, { ease = NO_EASE, easeStart = true } = {}) {
  const a = wrap(Math.atan2(q.z - p0.z, q.x - p0.x) - p0.th);
  if (Math.abs(a) < 1e-4) return [{ L: Math.hypot(q.x - p0.x, q.z - p0.z), k0: 0, k1: 0 }];
  const sg = Math.sign(a), k = sg / R;
  const le = ease(1 / R);
  const make = (ang) => {
    const l1 = le, l0 = easeStart ? le : 0;
    let L = ang * R + (l0 + l1) / 2; // 曲がる角 = k (L - l0/2 - l1/2)
    if (L < l0 + l1) {
      // 円の部分がない小さな曲がり: 緩和を縮める
      const kk = (sg * Math.sqrt(ang / Math.max(ang, (l0 + l1) / 2 / R))) / R;
      const m = l0 && l1 ? 1 : 0.5;
      const l = ang / Math.abs(kk) / m;
      return l0 ? [{ L: l, k0: 0, k1: kk }, { L: l, k0: kk, k1: 0 }] : [{ L: l, k0: kk, k1: 0 }];
    }
    return bend(k, L, l0, l1);
  };
  // 曲がり終えた向きの延長が q を通る角度を二分法で探す
  const miss = (ang) => {
    const e = endPose(p0, make(ang));
    const nx = -Math.sin(e.th), nz = Math.cos(e.th);
    return { m: sg * ((q.x - e.x) * nx + (q.z - e.z) * nz), t: (q.x - e.x) * Math.cos(e.th) + (q.z - e.z) * Math.sin(e.th) };
  };
  let lo = 1e-4, hi = null;
  for (let ang = 0.02; ang < 4.4; ang += 0.02) {
    const r = miss(ang);
    if (r.m <= 0) {
      if (r.t > 0) hi = ang;
      break;
    }
    lo = ang;
  }
  if (hi === null) return null;
  for (let i = 0; i < 50; i++) {
    const m = (lo + hi) / 2;
    if (miss(m).m > 0) lo = m;
    else hi = m;
  }
  const segs = make(hi), t = miss(hi).t;
  if (t > 0.05) segs.push({ L: t, k0: 0, k1: 0 });
  return segs;
}

/** 両端の位置と方位が決まっている 2 点を結ぶ */
export function connect(p0, p1, { ease = NO_EASE, easeStart = true, easeEnd = true, radius = null } = {}) {
  const dx = p1.x - p0.x, dz = p1.z - p0.z, c = Math.hypot(dx, dz);
  if (c < 1) return null;
  const D = wrap(p1.th - p0.th);
  const a = wrap(Math.atan2(dz, dx) - p0.th);
  if (Math.abs(D) < 1e-5 && Math.abs(c * Math.sin(a)) < 0.005 && Math.abs(a) < 1) return [{ L: c, k0: 0, k1: 0 }];

  // 1) 交点法: 両端の接線の交点が前にあるなら、曲線 1 つ + 直線
  const cr = Math.sin(D);
  if (Math.abs(cr) > 1e-4) {
    const d0 = (dx * Math.sin(p1.th) - dz * Math.cos(p1.th)) / cr;
    const d1 = (dx * Math.sin(p0.th) - dz * Math.cos(p0.th)) / -cr;
    const e1 = -d1;
    const back = e1 < 0 ? -e1 : null; // p1 から手前へ測った距離
    if (d0 > 0 && back !== null) {
      const T = Math.min(d0, back), sg = Math.sign(D), ang = Math.abs(D);
      const tangent = (R) => {
        const l = ease(1 / R);
        const L = ang * R + (easeStart ? l / 2 : 0) + (easeEnd ? l / 2 : 0);
        if (L < (easeStart ? l : 0) + (easeEnd ? l : 0)) return null;
        const segs = bend(sg / R, L, easeStart ? l : 0, easeEnd ? l : 0);
        const e = endPose({ x: 0, z: 0, th: 0 }, segs);
        const t1 = e.z / Math.sin(sg * ang);
        return { t0: e.x - t1 * Math.cos(ang), t1, segs };
      };
      const room = (r) => r && r.t0 <= d0 + 1e-9 && r.t1 <= back + 1e-9;
      let lo = 5, hi = T / Math.tan(ang / 2) + 1;
      let best = null;
      if (radius) {
        const r = tangent(radius);
        if (room(r)) best = r;
      }
      if (!best) {
        for (let i = 0; i < 60; i++) {
          const m = (lo + hi) / 2, r = tangent(m);
          if (room(r)) {
            best = r;
            lo = m;
          } else if (r === null) {
            lo = m;
          } else hi = m;
        }
      }
      if (best) {
        const out = [];
        if (d0 - best.t0 > 0.01) out.push({ L: d0 - best.t0, k0: 0, k1: 0 });
        out.push(...best.segs);
        if (back - best.t1 > 0.01) out.push({ L: back - best.t1, k0: 0, k1: 0 });
        return out;
      }
    }
  }

  // 2) 反向曲線など: 曲線 2 つ（まず緩和なしの双円弧、それを初期値に緩和つきを解く）
  const arcs = biarc(p0, p1);
  if (!arcs) return null;
  const [k1, L1, k2, L2] = arcs;
  const make = ([ka, kb, L]) => {
    const la = Math.min(ease(Math.abs(ka)), L * 0.3), lb = Math.min(ease(Math.abs(kb)), L * 0.3);
    return [...bend(ka, L, easeStart ? la : 0, la), ...bend(kb, L, lb, easeEnd ? lb : 0)];
  };
  const L = (L1 + L2) / 2;
  const s = newton(
    ([ka, kb, l]) => {
      if (l <= 0) return [1e6, 1e6, 1e6];
      const e = endPose(p0, make([ka, kb, l]));
      return [e.x - p1.x, e.z - p1.z, wrap(e.th - p1.th) * c];
    },
    [k1, k2, L],
    { scale: [Math.abs(k1) + 1e-5, Math.abs(k2) + 1e-5, L], tol: 1e-6, iter: 60 },
  );
  if (s && maxCurvature(make(s)) < 3 * Math.max(Math.abs(k1), Math.abs(k2))) return make(s);
  return [{ L: L1, k0: k1, k1 }, { L: L2, k0: k2, k1: k2 }];
}

/** 双円弧（接線の長さを等しくとる） */
function biarc(p0, p1) {
  const t0 = [Math.cos(p0.th), Math.sin(p0.th)], t1 = [Math.cos(p1.th), Math.sin(p1.th)];
  const v = [p1.x - p0.x, p1.z - p0.z];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1];
  const t = [t0[0] + t1[0], t0[1] + t1[1]];
  const den = 2 * (1 - dot(t0, t1)), vt = dot(v, t), vv = dot(v, v);
  let d;
  if (den < 1e-9) {
    const q = 4 * dot(v, t1);
    if (Math.abs(q) < 1e-9) return null;
    d = vv / q;
  } else d = (-vt + Math.sqrt(vt * vt + den * vv)) / den;
  if (!(d > 0)) return null;
  const m = [(p0.x + p1.x + d * (t0[0] - t1[0])) / 2, (p0.z + p1.z + d * (t0[1] - t1[1])) / 2];
  const arc = (x, z, th, q) => {
    const dx = q[0] - x, dz = q[1] - z, c = Math.hypot(dx, dz), a = wrap(Math.atan2(dz, dx) - th);
    const k = (2 * Math.sin(a)) / c;
    return [k, Math.abs(k) < 1e-9 ? c : (2 * a) / k, th + 2 * a];
  };
  const [ka, La, thm] = arc(p0.x, p0.z, p0.th, m);
  const [kb, Lb] = arc(m[0], m[1], thm, [p1.x, p1.z]);
  return La > 0 && Lb > 0 ? [ka, La, kb, Lb] : null;
}

// ---- 縦断線形 ---------------------------------------------------------------

/**
 * 高さの変化。勾配 g0 → gm → g1 を縦曲線（半径 rv）でつなぐ。
 * 返り値: [{L, g0, g1}]。g0 / g1 が null なら、その端は成り行き（中間の勾配と同じ）。
 */
export function gradeProfile(dy, L, g0, g1, rv) {
  if (g0 === null && g1 === null) return [{ L, g0: dy / L, g1: dy / L }];
  let l0 = 0, l1 = 0, gm = dy / L;
  for (let i = 0; i < 12; i++) {
    const a = g0 === null ? gm : g0, b = g1 === null ? gm : g1;
    l0 = g0 === null ? 0 : clamp(Math.abs(gm - a) * rv, 0, L * 0.45);
    l1 = g1 === null ? 0 : clamp(Math.abs(gm - b) * rv, 0, L * 0.45);
    gm = (dy - (a * l0) / 2 - (b * l1) / 2) / (L - l0 / 2 - l1 / 2);
  }
  const out = [];
  if (l0 > 1e-6) out.push({ L: l0, g0, g1: gm });
  out.push({ L: L - l0 - l1, g0: gm, g1: gm });
  if (l1 > 1e-6) out.push({ L: l1, g0: gm, g1 });
  return out;
}

export function splitGrades(gs, s) {
  const segs = gs.map((g) => ({ L: g.L, k0: g.g0, k1: g.g1 }));
  return splitSegs(segs, s).map((l) => l.map((g) => ({ L: g.L, g0: g.k0, g1: g.k1 })));
}

// ---- 評価 -------------------------------------------------------------------

const STEP = 4; // 表の間隔 (m)

/** 平面線形 + 縦断線形を、距離 s で評価できるようにしたもの */
export class Path {
  /**
   * start: {x, y, z, th}、end: 終点の位置（省略可。積分の誤差をならす）
   * cant(k): 曲率から、外側レールの高さの差 (m) を返す関数
   */
  constructor(start, segs, grades, { end = null, cant = () => 0, gauge = 1.067 } = {}) {
    this.start = start;
    this.segs = segs;
    this.grades = grades;
    this.length = totalLength(segs);
    this.cant = cant;
    this.gauge = gauge;
    this.nodes = []; // 表: s, x, z, th, 区間, 区間内の距離
    let { x, z, th } = start;
    let s = 0;
    const d = { x: 0, z: 0 };
    for (const g of segs) {
      const n = Math.max(1, Math.ceil(g.L / STEP));
      const h = g.L / n;
      for (let i = 0; i < n; i++) {
        this.nodes.push({ s: s + i * h, x, z, th, g, u: i * h });
        advance(g, th, i * h, (i + 1) * h, d);
        x += d.x;
        z += d.z;
      }
      th += turn(g, g.L);
      s += g.L;
    }
    this.end = { x, z, th };
    this.ex = end ? (end.x - x) / this.length : 0;
    this.ez = end ? (end.z - z) / this.length : 0;
    this.ys = [];
    let y = start.y, t = 0;
    for (const g of grades) {
      this.ys.push({ s: t, y, g });
      y += ((g.g0 + g.g1) / 2) * g.L;
      t += g.L;
    }
    this.end.y = y;
    this._i = 0;
  }

  /** 距離 s の位置と姿勢: x, y, z, th（方位）, g（勾配）, k（曲率）, c（カント m、右カーブで左が高いとき正） */
  at(s, out = {}) {
    s = clamp(s, 0, this.length);
    const N = this.nodes;
    let i = this._i;
    if (!(N[i].s <= s && (i + 1 >= N.length || N[i + 1].s > s))) {
      let lo = 0, hi = N.length - 1;
      while (lo < hi) {
        const m = (lo + hi + 1) >> 1;
        if (N[m].s <= s) lo = m;
        else hi = m - 1;
      }
      i = this._i = lo;
    }
    const n = N[i], u = n.u + (s - n.s);
    const d = advance(n.g, n.th, n.u, u, tmp);
    out.x = n.x + d.x + this.ex * s;
    out.z = n.z + d.z + this.ez * s;
    out.th = n.th + turn(n.g, u);
    out.k = n.g.k0 + ((n.g.k1 - n.g.k0) * u) / n.g.L;
    let j = this.ys.length - 1;
    while (j > 0 && this.ys[j].s > s) j--;
    const v = this.ys[j], w = s - v.s;
    out.g = v.g.g0 + ((v.g.g1 - v.g.g0) * w) / Math.max(v.g.L, 1e-9);
    out.y = v.y + ((v.g.g0 + out.g) / 2) * w;
    out.c = Math.sign(out.k) * this.cant(Math.abs(out.k));
    return out;
  }

  /** 点 (x, z) にいちばん近い位置。{s, d, side}（side: 右が正の横距離） */
  nearest(x, z) {
    let best = Infinity, bs = 0;
    const N = this.nodes;
    for (let i = 0; i <= N.length; i++) {
      const p = i < N.length ? N[i] : this.end;
      const q = (p.x - x) ** 2 + (p.z - z) ** 2;
      if (q < best) {
        best = q;
        bs = i < N.length ? p.s : this.length;
      }
    }
    const o = {};
    for (let it = 0; it < 6; it++) {
      this.at(bs, o);
      const t = (x - o.x) * Math.cos(o.th) + (z - o.z) * Math.sin(o.th);
      const side = -(x - o.x) * Math.sin(o.th) + (z - o.z) * Math.cos(o.th);
      bs = clamp(bs + t / Math.max(0.3, 1 - o.k * side), 0, this.length);
      if (Math.abs(t) < 1e-4) break;
    }
    this.at(bs, o);
    return { s: bs, d: Math.hypot(x - o.x, z - o.z), side: -(x - o.x) * Math.sin(o.th) + (z - o.z) * Math.cos(o.th) };
  }
}
const tmp = { x: 0, z: 0 };
