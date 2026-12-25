// 分岐器: トングレール、クロッシング、ガードレール、長いまくらぎの配置
import { frameAt, frameMatrix } from "./kit.js";
import { FORMATION } from "./ground.js";

const HEAD = 0.0325; // レール頭部の半幅
const GAP = 0.115; // レールの中心どうしの間隔（頭部の幅 65 mm + 輪が通るすき間 50 mm）
const THROW = 0.12; // トングレールの開き
const STEP = 0.6;

/** 分岐器ごとに、基準線と分岐線の離れの表を作る。離れないとき（表が作れないとき）は null */
export function layout(net, t) {
  const { node, side, edges } = t;
  const main = edges.find((e) => !e.turnout) || edges[0];
  const branch = edges.find((e) => e !== main);
  const dirOf = (e) => (e.a === node.id && e.aSide === side ? 1 : -1);
  const dm = dirOf(main), db = dirOf(branch);
  const tab = [];
  const o = {};
  const max = Math.min(main.length, branch.length, 140);
  let sigma = 0;
  for (let u = 0; u <= max; u += 0.5) {
    branch.path.at(db > 0 ? u : branch.length - u, o);
    // 基準線の近い位置は u のすぐそばにある
    const p = {};
    let m = tab.length ? tab[tab.length - 1].t + 0.5 : 0;
    for (let i = 0; i < 4; i++) {
      main.path.at(dm > 0 ? m : main.length - m, p);
      m = Math.max(0, Math.min(main.length, m + ((o.x - p.x) * Math.cos(p.th) + (o.z - p.z) * Math.sin(p.th)) * dm));
    }
    const lat = (-(o.x - p.x) * Math.sin(p.th) + (o.z - p.z) * Math.cos(p.th)) * dm;
    if (!sigma && Math.abs(lat) > 0.01) sigma = Math.sign(lat);
    tab.push({ u, t: m, d: Math.abs(lat) });
    if (Math.abs(lat) > 2.35) break;
  }
  if (!sigma) return null;
  const find = (k, v) => {
    for (let i = 1; i < tab.length; i++) {
      if (tab[i][k] >= v) {
        const a = tab[i - 1], b = tab[i], f = (v - a[k]) / Math.max(1e-9, b[k] - a[k]);
        return { u: a.u + (b.u - a.u) * f, t: a.t + (b.t - a.t) * f, d: a.d + (b.d - a.d) * f };
      }
    }
    return null;
  };
  const last = tab[tab.length - 1];
  const at = (k, v) => find(k, v) || last;
  return { node, side, main, branch, dm, db, sigma, tab, end: last, at, cross: find("d", main.path.gauge + 0.065), open: main.id !== node.sw[side] };
}

/** 分岐器で特別に描く範囲 [{edge, s0, s1, rail}]。rail: 省くレール（+1 右 / -1 左 / 0 まくらぎだけ） */
export function zones(L) {
  const r = (e, d, x) => (d > 0 ? [0, x] : [e.length - x, e.length]);
  const [a0, a1] = r(L.main, L.dm, L.end.t), [b0, b1] = r(L.branch, L.db, L.end.u);
  return [
    { edge: L.main.id, s0: a0, s1: a1, rail: L.sigma * L.dm, turnout: L },
    { edge: L.branch.id, s0: b0, s1: b1, rail: -L.sigma * L.db, turnout: L, branch: true },
  ];
}

/** 分岐器の部品を Builder に積む */
export function buildTurnout(b, L, kit, tkit, full) {
  const kind = L.main.kind, K = kind === "narrow" ? "Narrow" : "Standard";
  const parts = full ? kit.parts : kit.lod, tp = full ? tkit.parts : tkit.lod;
  const F = FORMATION[kind], sg = L.sigma, h = kit.extras.rail_y, end = L.end;
  // 節点から出ていく向きの枠
  const out = (e, d) => (x) => {
    const f = frameAt(e.path, d > 0 ? x : e.length - x);
    if (d < 0) for (const i of [3, 4, 5, 9, 10, 11]) f[i] = -f[i];
    return f;
  };
  const M = out(L.main, L.dm), B = out(L.branch, L.db);
  const rail = parts.Rail_R, module = kit.extras.module;

  /** lat(x): 中心からの横位置（右が正）。clamp(x): 頭部を削る限界 {min, max} */
  const run = (F0, x0, x1, lat, { clamp = null, dy = 0 } = {}) => {
    const n = Math.max(1, Math.ceil((x1 - x0) / STEP)), l = (x1 - x0) / n;
    for (let i = 0; i < n; i++) {
      const a = x0 + i * l;
      b.bend(rail, (x) => {
        const f = F0(a + x);
        f._c = lat(a + x);
        f._k = clamp ? clamp(a + x) : null;
        return f;
      }, {
        sx: l / module, dy,
        adjust: (v, f) => {
          v[2] += f._c;
          if (f._k) {
            if (f._k.min !== undefined && v[2] < f._k.min) v[2] = f._k.min;
            if (f._k.max !== undefined && v[2] > f._k.max) v[2] = f._k.max;
          }
        },
      });
    }
  };
  const X = L.cross; // レールどうしが交わるところ
  const heel = L.at("d", 0.14);
  const dm = (x) => L.at("t", x).d, db = (x) => L.at("u", x).d;
  // 開いている側のトングレールは、先端を THROW だけ内側へ寄せる
  const slack = (x, len, open) => (open ? THROW * Math.max(0, 1 - x / len) ** 1.5 : 0);
  // 基準線の内側のレール（分岐側のレール）
  const wingEnd = 1.3;
  const wing = (d) => Math.max(h, d - h + GAP);
  const flare = (x, c, w) => 0.05 * Math.max(0, (Math.abs(x - c) - w) / 0.5);
  const lim = (v) => (sg > 0 ? { max: v } : { min: -v });
  const limB = (v) => (sg > 0 ? { min: -v } : { max: v });
  const aEnd = X ? Math.min(X.t + wingEnd, end.t) : end.t, bEnd = X ? Math.min(X.u + wingEnd, end.u) : end.u;
  run(M, 0, aEnd, (x) => sg * ((X ? wing(dm(x)) : h) - slack(x, heel.t, L.open)), {
    clamp: (x) => (x < heel.t * 1.4 ? lim(h + dm(x) - HEAD - slack(x, heel.t, L.open)) : null),
  });
  run(B, 0, bEnd, (x) => -sg * ((X ? wing(db(x)) : h) - slack(x, heel.u, !L.open)), {
    clamp: (x) => (x < heel.u * 1.4 ? limB(h + db(x) - HEAD - slack(x, heel.u, !L.open)) : null),
  });
  if (X) {
    const nose = L.at("d", 2 * h + 0.03);
    if (nose.t < end.t) {
      run(M, nose.t, end.t, () => sg * h);
      run(B, nose.u, end.u, () => -sg * h, { dy: -0.0015 });
    }
    // ガードレール
    const g = 1.8;
    run(M, Math.max(0, X.t - g), Math.min(end.t, X.t + g), (x) => -sg * (h - GAP - flare(x, X.t, g - 0.5)));
    run(B, Math.max(0, X.u - g), Math.min(end.u, X.u + g), (x) => sg * (h - GAP - flare(x, X.u, g - 0.5)));
  }

  // まくらぎ: 基準線に直角に、両方の線路の下まで伸ばす
  const half = kind === "narrow" ? 1.05 : 1.25;
  const sleeper = tp[`TurnoutSleeper${K}`], seat = tp[`Seat${K}`];
  const pitch = kit.extras.pitch, n = Math.floor(end.t / pitch);
  for (let i = 0; i <= n; i++) {
    const t = (i + 0.5) * pitch;
    if (t > end.t) break;
    const f = M(t), d = dm(t), w = 2 * half + d;
    // 部品は z = -1〜0 の 1 m
    b.put(sleeper, frameMatrix(f, b.origin, 0, 0, sg > 0 ? half + d : half, { sz: w }));
    if (!full) continue;
    const zs = [-sg * h, sg * (h + d)];
    if (d > 0.14) zs.push(sg * h, sg * (d - h));
    for (const z of zs) if (!(X && Math.abs(d - 2 * h) < 0.2 && Math.abs(Math.abs(z) - h) < 0.12 && z * sg > 0)) b.put(seat, frameMatrix(f, b.origin, 0, 0, z));
  }
  b.put(tp[`PointMachine${K}`], frameMatrix(M(0.35), b.origin, 0, 0, 0, { turn: sg < 0 }));
  return F;
}
