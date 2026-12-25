// 線形とネットワークの計算の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { Path, bendThenLine, connect, curveTo, endPose, offsetSegs, reverseSegs, splitSegs, totalLength, maxCurvature, gradeProfile, wrap } from "../../site/sim/js/curve.js";
import { Network, KINDS, easeFor, cantFor, speedLimit } from "../../site/sim/js/network.js";

const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
const rng = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);

test("円曲線は四分円の終点に着く", () => {
  const e = endPose({ x: 0, z: 0, th: 0 }, [{ L: (Math.PI / 2) * 300, k0: 1 / 300, k1: 1 / 300 }]);
  near(e.x, 300, 1e-6); near(e.z, 300, 1e-6); near(e.th, Math.PI / 2, 1e-12);
});

test("curveTo: 緩和曲線つきでも指定した点に着く", () => {
  const r = rng(11), ease = easeFor("narrow");
  for (let i = 0; i < 300; i++) {
    const p = { x: r() * 100, z: r() * 100, th: r() * 6 }, a = (r() - 0.5) * 2.4, c = 200 + r() * 1500;
    const q = { x: p.x + c * Math.cos(p.th + a), z: p.z + c * Math.sin(p.th + a) };
    const s = curveTo(p, q, { ease }), e = endPose(p, s);
    near(e.x, q.x, 1e-3); near(e.z, q.z, 1e-3);
  }
});

test("bendThenLine: 半径を守り、点を通る", () => {
  const ease = easeFor("narrow");
  for (const [a, c] of [[0.5, 900], [-0.9, 1200], [0.05, 800], [1.5, 1500], [2.4, 2500]]) {
    const p = { x: 0, z: 0, th: 0.3 }, q = { x: c * Math.cos(0.3 + a), z: c * Math.sin(0.3 + a) };
    const s = bendThenLine(p, q, 300, { ease });
    const e = endPose(p, s);
    near(e.x, q.x, 1e-2, `a=${a}`); near(e.z, q.z, 1e-2, `a=${a}`);
    assert.ok(maxCurvature(s) <= 1 / 300 + 1e-9);
  }
});

test("connect: 位置と方位の両方が合う", () => {
  const r = rng(5), ease = easeFor("narrow");
  let n = 0;
  for (let i = 0; i < 400; i++) {
    const p = { x: 0, z: 0, th: r() * 6 }, q = { x: (r() - 0.5) * 3000, z: (r() - 0.5) * 3000, th: r() * 6 };
    const s = connect(p, q, { ease });
    if (!s) continue;
    n++;
    const e = endPose(p, s);
    near(e.x, q.x, 5e-3, i); near(e.z, q.z, 5e-3, i); near(wrap(e.th - q.th), 0, 1e-5, i);
    assert.ok(s.every((g) => g.L > 0));
  }
  assert.ok(n > 380, `解けた数 ${n}`);
});

test("分割しても形が変わらない / 逆向きにたどると始点に戻る", () => {
  const segs = [{ L: 60, k0: 0, k1: 1 / 400 }, { L: 200, k0: 1 / 400, k1: 1 / 400 }, { L: 60, k0: 1 / 400, k1: 0 }];
  const p = { x: 5, z: 7, th: 1 }, e = endPose(p, segs);
  for (const s of [10, 60, 133.3, 300]) {
    const [a, b] = splitSegs(segs, s);
    near(totalLength(a), s, 1e-9);
    const m = endPose(endPose(p, a), b);
    near(m.x, e.x, 1e-7); near(m.z, e.z, 1e-7); near(m.th, e.th, 1e-12);
  }
  const back = endPose({ ...e, th: e.th + Math.PI }, reverseSegs(segs));
  near(back.x, p.x, 1e-6); near(back.z, p.z, 1e-6);
});

test("平行線は間隔を保つ", () => {
  const segs = [{ L: 100, k0: 0, k1: 0 }, { L: 80, k0: 0, k1: 1 / 500 }, { L: 300, k0: 1 / 500, k1: 1 / 500 }, { L: 80, k0: 1 / 500, k1: 0 }];
  const A = new Path({ x: 0, y: 0, z: 0, th: 0 }, segs, [{ L: totalLength(segs), g0: 0, g1: 0 }]);
  const o = offsetSegs(segs, 4.3), B = new Path({ x: 0, y: 0, z: 4.3, th: 0 }, o, [{ L: totalLength(o), g0: 0, g1: 0 }]);
  for (let s = 0; s <= B.length; s += 20) { const q = B.at(s); near(A.nearest(q.x, q.z).d, 4.3, 0.005, s); }
});

test("縦断線形は高さの差を満たす", () => {
  for (const [dy, L, g0, g1] of [[8, 600, 0, 0], [-5, 400, 0.01, null], [3, 300, null, -0.005], [12, 900, 0.02, 0.01]]) {
    const g = gradeProfile(dy, L, g0, g1, 3000);
    near(g.reduce((a, q) => a + ((q.g0 + q.g1) / 2) * q.L, 0), dy, 1e-3);
    near(g.reduce((a, q) => a + q.L, 0), L, 1e-9);
  }
});

test("カントと制限速度は実際の線路の範囲に入る", () => {
  const v = (k, R) => speedLimit(k, 1 / R, cantFor(k, 1 / R));
  near(v("narrow", 300), 75, 10); near(v("narrow", 600), 95, 0);
  assert.ok(v("slab", 2500) >= 230 && v("slab", 2500) <= 270, v("slab", 2500));
  assert.equal(v("slab", 4000), 300);
});

function line(net, pts, opt) {
  let from = pts[0], out = [];
  for (const q of pts.slice(1)) {
    const plan = net.plan(from, q, opt);
    assert.deepEqual(plan.errors, [], JSON.stringify(q));
    const r = net.build(from, q, plan);
    out.push(r.edge);
    from = r.end;
  }
  return { edges: out, end: from };
}

test("引く・つなぐ・分岐する・切り替える", () => {
  const net = new Network();
  const { edges, end } = line(net, [{ x: 0, y: 0, z: 0 }, { x: 400, y: 0, z: 0 }, { x: 900, y: 2, z: 200 }]);
  assert.equal(net.nodes.size, 3);
  // 節点で位置・方位・勾配が連続
  const p = edges[0].path.at(edges[0].length), q = edges[1].path.at(0);
  near(p.x, q.x, 1e-6); near(wrap(p.th - q.th), 0, 1e-9); near(p.g, q.g, 1e-9);
  // 途中から分岐
  const from = { edge: edges[0], s: 150, dir: 1 }, to = { x: 330, y: 0, z: -40 };
  const plan = net.plan(from, to);
  assert.deepEqual(plan.errors, []);
  assert.ok(plan.turnout);
  const b = net.build(from, to, plan);
  const t = net.turnouts();
  assert.equal(t.length, 1);
  assert.equal(t[0].edges.length, 2);
  // 選択どおりに進む
  const first = [...net.edges.values()].find((e) => e.b === t[0].node.id && e.bSide === -t[0].side);
  const n1 = net.next(first, 1).edge.id;
  net.throwSwitch(t[0].node, t[0].side);
  const n2 = net.next(first, 1).edge.id;
  assert.notEqual(n1, n2);
  assert.ok([n1, n2].includes(b.edge.id));
  // 背向（合流）側からは 1 本だけ
  assert.equal(net.next(b.edge, -1).edge.id, first.id);
  assert.equal(net.deadEnds().length, 3);
  assert.ok(end.node);
});

test("一周つなぐと行き止まりがなくなり、回り続けられる", () => {
  const net = new Network();
  const A = line(net, [{ x: 0, y: 0, z: 0 }, { x: 500, y: 0, z: 0 }, { x: 500, y: 0, z: 800 }]);
  const start = [...net.nodes.values()][0];
  const to = { node: start, side: -1 };
  const plan = net.plan(A.end, to);
  assert.deepEqual(plan.errors, []);
  net.build(A.end, to, plan);
  assert.equal(net.deadEnds().length, 0);
  let c = { edge: A.edges[0], dir: 1 }, seen = new Set();
  for (let i = 0; i < 9; i++) { seen.add(c.edge.id); c = net.next(c.edge, c.dir); assert.ok(c); }
  assert.equal(seen.size, 3);
});

test("保存して読み戻すと同じ形になる", () => {
  const net = new Network();
  const { edges } = line(net, [{ x: 0, y: 5, z: 0 }, { x: 600, y: 9, z: 0 }, { x: 1100, y: 9, z: 300 }], { kind: "slab" });
  net.addStation(edges[0], 300, { name: "試験", len: 100 });
  net.parallel(edges[0], 1);
  const m = Network.fromJSON(JSON.parse(JSON.stringify(net)));
  assert.equal(m.edges.size, 3); assert.equal(m.stations.size, 1);
  for (const [id, e] of net.edges) {
    const f = m.edges.get(id);
    for (const s of [0, 0.3, 0.8, 1]) { const p = e.path.at(s * e.length), q = f.path.at(s * f.length); near(p.x, q.x, 1e-3); near(p.y, q.y, 1e-3); near(p.z, q.z, 1e-3); }
  }
  assert.throws(() => Network.fromJSON({ v: 1, nodes: [["n1", null, 0, 0, 0, 0, {}]], edges: [] }));
});

test("ホームのある線路を切っても、駅の位置は変わらない", () => {
  const net = new Network();
  const { edges } = line(net, [{ x: 0, y: 0, z: 0 }, { x: 600, y: 0, z: 0 }]);
  const st = net.addStation(edges[0], 450, { len: 60 });
  net.split(edges[0], 200);
  const p = net.edges.get(st.edge).path.at(st.s);
  near(p.x, 450, 1e-6);
  assert.ok(KINDS.narrow.gauge < KINDS.slab.gauge);
});
