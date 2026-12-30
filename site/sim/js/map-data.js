// 地図のもとになる計算（描画に依存しない）: 線路の形、通しの経路、駅の並び、点から経路への射影
import { structures, inTunnel } from "./ground.js";

const shapes = new WeakMap();

/** 線路 e の形 {s, x, z: 点の並び, tun: [[始めの点, 終わりの点], ...], box}。曲線は 0.4 m 以内の折れ線にする */
export function shape(e) {
  let q = shapes.get(e);
  if (q && q.rev === e.rev) return q;
  const S = new Set([0, e.length]);
  let s = 0;
  for (const g of e.segs) {
    const k = Math.max(Math.abs(g.k0), Math.abs(g.k1));
    const n = k > 1e-7 ? Math.min(500, Math.max(1, Math.ceil(g.L / Math.sqrt(3.2 / k)))) : 1;
    for (let i = 1; i <= n; i++) S.add(Math.min(e.length, s + (g.L * i) / n));
    s += g.L;
  }
  const T = structures(e).filter((t) => inTunnel(t.type));
  for (const t of T) S.add(Math.max(0, t.s0)).add(Math.min(e.length, t.s1));
  const l = [...S].sort((a, b) => a - b), f = {};
  q = { rev: e.rev, s: l, x: [], z: [], y: [], tun: [], box: { x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity } };
  for (const v of l) {
    e.path.at(v, f);
    q.x.push(f.x);
    q.z.push(f.z);
    q.y.push(f.y);
    q.box.x0 = Math.min(q.box.x0, f.x);
    q.box.x1 = Math.max(q.box.x1, f.x);
    q.box.z0 = Math.min(q.box.z0, f.z);
    q.box.z1 = Math.max(q.box.z1, f.z);
  }
  for (const t of T) q.tun.push([l.indexOf(Math.max(0, t.s0)), l.indexOf(Math.min(e.length, t.s1))]);
  shapes.set(e, q);
  return q;
}

/** 線路全体の範囲 */
export function bounds(net) {
  const b = { x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity };
  for (const e of net.edges.values()) {
    const q = shape(e).box;
    b.x0 = Math.min(b.x0, q.x0);
    b.x1 = Math.max(b.x1, q.x1);
    b.z0 = Math.min(b.z0, q.z0);
    b.z1 = Math.max(b.z1, q.z1);
  }
  return b.x0 <= b.x1 ? b : { x0: -500, x1: 500, z0: -500, z1: 500 };
}

/** 線路 e から dir の向きへ、本線（分岐側でないほう、複線の相手がある線、速いほう）を選んで次の線路へ */
function onward(net, e, dir) {
  const node = net.nodes.get(dir > 0 ? e.b : e.a), side = -(dir > 0 ? e.bSide : e.aSide);
  const l = net.at(node, side);
  if (!l.length) return null;
  const rank = (q) => (q.turnout ? 0 : 4) + (q.pair ? 2 : 0) + (q.id === node.sw[side] ? 1 : 0);
  const n = l.reduce((a, b) => (rank(b) > rank(a) ? b : a));
  return { edge: n, dir: n.a === node.id && n.aSide === side ? 1 : -1 };
}

/** 駅の構内などの線路 edge から近い、複線の本線。なければ null */
function mainNear(net, edge, reach = 3000) {
  const seen = new Set([edge]), todo = [[edge, 1, 0], [edge, -1, 0]];
  while (todo.length) {
    const [e, dir, far] = todo.shift(), node = net.nodes.get(dir > 0 ? e.b : e.a), side = -(dir > 0 ? e.bSide : e.aSide);
    for (const n of net.at(node, side)) {
      if (n.pair && n.length > 1000) return n;
      if (seen.has(n) || far > reach) continue;
      seen.add(n);
      todo.push([n, n.a === node.id && n.aSide === side ? 1 : -1, far + n.length]);
    }
  }
  return null;
}

/**
 * 線路 edge を通る、端から端までの本線の経路 {items: [{edge, dir, u0}], length, loop}。edge が本線に沿った駅の構内の線路なら、その本線の経路。
 * 向きは、線路の向き（路線データでは起点 → 終点）に多く合うほうにそろえる
 */
export function through(net, edge) {
  const m = edge.pair ? null : mainNear(net, edge);
  if (m) {
    const c = walkThrough(net, m), t = trace(c), q = shape(edge);
    // 本線の下をくぐる支線などは、近くても高さが違う
    if (q.x.every((x, i) => ((p) => p.d < 60 && Math.abs(pointAt(t, p.u).y - q.y[i]) < 4)(project(t, x, q.z[i])))) return c;
  }
  return walkThrough(net, edge);
}

function walkThrough(net, edge) {
  const seen = new Set([edge]);
  const walk = (dir) => {
    const out = [];
    for (let q = onward(net, edge, dir); q; q = onward(net, q.edge, q.dir)) {
      if (seen.has(q.edge)) return [out, q.edge === edge];
      seen.add(q.edge);
      out.push(q);
    }
    return [out, false];
  };
  const [a, loop] = walk(1), [b] = loop ? [[]] : walk(-1);
  let items = [...b.reverse().map((q) => ({ edge: q.edge, dir: -q.dir })), { edge, dir: 1 }, ...a];
  if (items.reduce((v, q) => v + q.dir * q.edge.length, 0) < 0) items = items.reverse().map((q) => ({ edge: q.edge, dir: -q.dir }));
  let u = 0;
  for (const q of items) {
    q.u0 = u;
    u += q.edge.length;
  }
  return { items, length: u, loop };
}

/** 通しの経路を、折れ線 {u, x, z, y, tun: [[u0, u1], ...]} にする。高さのために 250 m 以内ごとに点を取る */
export function trace(chain) {
  const out = { u: [], x: [], z: [], y: [], tun: [], length: chain.length, loop: chain.loop };
  const f = {};
  for (const { edge, dir, u0 } of chain.items) {
    const q = shape(edge), S = [];
    q.s.forEach((s, i) => {
      if (i) for (let n = Math.ceil((s - q.s[i - 1]) / 250), k = 1; k < n; k++) S.push(q.s[i - 1] + ((s - q.s[i - 1]) * k) / n);
      S.push(s);
    });
    for (const s of dir > 0 ? S : S.reverse()) {
      edge.path.at(s, f);
      out.u.push(u0 + (dir > 0 ? s : edge.length - s));
      out.x.push(f.x);
      out.z.push(f.z);
      out.y.push(f.y);
    }
    const T = q.tun.map(([a, b]) => (dir > 0 ? [u0 + q.s[a], u0 + q.s[b]] : [u0 + edge.length - q.s[b], u0 + edge.length - q.s[a]]));
    for (const t of dir > 0 ? T : T.reverse()) {
      const last = out.tun[out.tun.length - 1];
      if (last && t[0] - last[1] < 1) last[1] = t[1];
      else out.tun.push(t);
    }
  }
  return out;
}

/** 点 (x, z) にいちばん近い、折れ線 t の上の位置 {u, d: 離れ, i} */
export function project(t, x, z) {
  let best = { u: 0, d: Infinity, i: 0 };
  for (let i = 1; i < t.u.length; i++) {
    const ax = t.x[i - 1], az = t.z[i - 1], bx = t.x[i] - ax, bz = t.z[i] - az, l = bx * bx + bz * bz;
    const k = l > 0 ? Math.min(1, Math.max(0, ((x - ax) * bx + (z - az) * bz) / l)) : 0;
    const d = Math.hypot(ax + bx * k - x, az + bz * k - z);
    if (d < best.d) best = { u: t.u[i - 1] + (t.u[i] - t.u[i - 1]) * k, d, i };
  }
  return best;
}

/** 折れ線 t の、起点から u の点 {x, z, y} */
export function pointAt(t, u) {
  let a = 0, b = t.u.length - 1;
  while (b - a > 1) {
    const m = (a + b) >> 1;
    if (t.u[m] <= u) a = m;
    else b = m;
  }
  const w = t.u[b] - t.u[a], k = w > 0 ? Math.min(1, Math.max(0, (u - t.u[a]) / w)) : 0;
  const f = (l) => l[a] + (l[b] - l[a]) * k;
  return { x: f(t.x), z: f(t.z), y: f(t.y) };
}

/** 同じ名前で近くにあるホームをまとめた駅 [{name, x, z, y, list: [ホーム, ...], at: [[x, z, y], ...]}]。at はホームのある線路の上の点 */
export function stations(net) {
  const out = [], f = {};
  for (const st of net.stations.values()) {
    const e = net.edges.get(st.edge);
    if (!e) continue;
    e.path.at(st.s, f);
    const q = out.find((o) => o.name === st.name && Math.hypot(o.x - f.x, o.z - f.z) < 1500);
    if (!q) {
      out.push({ name: st.name, x: f.x, z: f.z, y: f.y, list: [st], at: [[f.x, f.z, f.y]] });
      continue;
    }
    const n = q.list.push(st);
    q.at.push([f.x, f.z, f.y]);
    for (const k of ["x", "y", "z"]) q[k] += (f[k] - q[k]) / n;
  }
  return out;
}

/** 経路 t に沿って並べた駅。どのホームの線路も near (m) より離れている駅（支線など）は、u を null にして最後に置く */
export function along(t, list, near = 20) {
  return list.map((q) => {
    const on = q.at.map(([x, z, y]) => ({ y, ...project(t, x, z) })).filter((p) => p.d < near && Math.abs(p.y - t.y[p.i]) < 8);
    if (!on.length) return { ...q, u: null };
    const p = on.reduce((a, p) => (p.d < a.d ? p : a));
    return { ...q, u: p.u, y: p.y };                       // 標高は、この経路のホームの値（並んで走るほかの線と平均しない）
  }).sort((a, b) => (a.u ?? Infinity) - (b.u ?? Infinity));
}

/** ちょうどよい目盛りの間隔（1, 2, 5 × 10ⁿ）。大きくても most を超えない個数にする */
export function tick(range, most) {
  const r = range / most, p = 10 ** Math.floor(Math.log10(r));
  return [1, 2, 5, 10].map((k) => k * p).find((v) => v >= r * (1 - 1e-9));
}
