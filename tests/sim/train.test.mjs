// 走行計算の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Network } from "../../site/sim/js/network.js";
import { Train } from "../../site/sim/js/train.js";
import { VEHICLES } from "../../site/sim/js/vehicles.js";

const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
function straight(len, kind = "narrow", dy = 0) {
  const net = new Network();
  const a = { x: 0, y: 0, z: 0 }, b = { x: len, y: dy, z: 0 };
  const e = net.build(a, b, net.plan(a, b, { kind })).edge;
  return { net, e };
}
const put = (net, id, edge, s, units, dir = 1) => {
  const t = new Train(net, VEHICLES[id], { model: id, variant: "x", units: units || VEHICLES[id].defaultUnits, edge, s, dir });
  assert.ok(t.fitsTrack());
  return t;
};
const run = (t, sec, dt = 0.05, others = []) => { for (let i = 0; i < sec / dt; i++) t.step(dt, others); };

for (const [id, kind, accel] of [["kiha101", "narrow", 2.0], ["n700a", "slab", 2.6], ["e4", "slab", 1.65]]) {
  test(`${id}: 起動加速度と最高速度`, () => {
    const { net, e } = straight(60000, kind);
    e.limits = [{ s0: 0, s1: e.length, v: 999 }];
    const t = put(net, id, e, 300);
    t.guard = false;
    t.setBrake(0);
    t.setPower(99);
    run(t, 3);
    const v = t.kmh;
    run(t, 5);
    near((t.kmh - v) / 5, accel, 0.12, "起動加速度 km/h/s");
    run(t, 600, 0.1);
    assert.ok(t.kmh > t.def.maxSpeed - 6 && t.kmh < t.def.maxSpeed + 6, `最高速度 ${t.kmh}`);
  });
  test(`${id}: 非常ブレーキの減速度`, () => {
    const { net, e } = straight(20000, kind);
    const t = put(net, id, e, 300);
    t.guard = false;
    t.v = 60 / 3.6;
    t.setBrake(t.EB);
    run(t, 2);
    const v = t.kmh;
    run(t, 3);
    near((v - t.kmh) / 3, t.def.emergency(40) * 3.6, 0.35);
    run(t, 20);
    assert.equal(t.v, 0);
  });
}

test("上り勾配では加速が鈍り、ブレーキなしの停車位置から後ろへ転がらない", () => {
  const f = straight(8000), g = straight(8000, "narrow", 200);
  const a = put(f.net, "kiha101", f.e, 100), b = put(g.net, "kiha101", g.e, 100);
  for (const t of [a, b]) { t.guard = false; t.setPower(5); run(t, 40); }
  assert.ok(b.kmh < a.kmh - 15, `${a.kmh} / ${b.kmh}`);
});

test("自動運転は駅の停止位置に 50 cm 以内で止まり、発車する", () => {
  for (const [id, kind, len] of [["kiha101", "narrow", 60], ["e4", "slab", 220], ["n700a", "slab", 220]]) {
    const { net, e } = straight(14000, kind);
    const st = net.addStation(e, 11000, { len });
    const t = put(net, id, e, 200);
    t.auto = true;
    t.setBrake(0);
    let arrived = null, top = 0;
    for (let i = 0; i < 900 / 0.05 && !arrived; i++) { t.step(0.05); top = Math.max(top, t.kmh); arrived = t.events.find((q) => q.type === "arrive"); }
    assert.ok(arrived, `${id} が着かない（${t.kmh} km/h）`);
    near(arrived.error, 0, 0.5, id);
    assert.equal(arrived.station.id, st.id);
    assert.ok(top <= Math.min(t.def.maxSpeed, e.limits[0].v) + 0.5, `${id} ${top}`);
    run(t, 40);
    assert.ok(t.v > 3, `${id} が発車しない`);
  }
});

test("E4 系 16 両: 車両の並びが GLB と合い、駅の停止位置に止まる", () => {
  const def = VEHICLES.e4, c16 = def.consist(16), c8 = def.consist(8);
  assert.deepEqual(c16.cars.map((c) => c.node), Array.from({ length: 16 }, (_, i) => `Car${[16, 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1][i]}`));
  near(c16.length, 402.1, 1e-6);
  // 隣り合う車両の間は 0〜0.2 m。中央の連結部だけは、連結面が先端より 0.35 m 後ろにあるので、先端どうしが 0.7 m 重なる
  const span = (q) => q.ends.map((e) => q.c + q.sgn * e).sort((x, y) => x - y);
  const gaps = c16.cars.slice(1).map((q, i) => span(c16.cars[i])[0] - span(q)[1]);
  for (const [i, g] of gaps.entries()) near(g, i === 7 ? -0.7 : 0.1, i === 7 ? 0.001 : 0.101, `${16 - i} 号車と ${15 - i} 号車の間`);
  for (const [cars, file] of [[c16.cars, "e4_toki_16_lod1"], [c8.cars, "e4_toki_lod1"]]) {
    const buf = readFileSync(new URL(`../../models/e4/game/${file}.glb`, import.meta.url));
    const { nodes } = JSON.parse(buf.subarray(20, 20 + buf.readUInt32LE(12)).toString("utf8"));
    const at = {}, walk = (i, x) => { const n = nodes[i], u = x + (n.translation?.[0] || 0); at[n.name] = u; if (!/^Car/.test(n.name)) (n.children || []).forEach((k) => walk(k, u)); };
    const kids = new Set(nodes.flatMap((n) => n.children || []));
    nodes.forEach((_, i) => { if (!kids.has(i)) walk(i, 0); });
    for (const q of cars) {
      const name = Object.keys(at).find((k) => k === q.node || k.startsWith(`${q.node}_`));
      assert.ok(name, `${file} に ${q.node} が無い`);
      near(at[name], q.c, 0.002, `${file} ${name}`);
    }
  }
  const { net, e } = straight(16000, "slab");
  net.addStation(e, 12000, { len: 420 });
  const t = put(net, "e4", e, 420, 16);
  t.auto = true;
  t.setBrake(0);
  let arrived = null;
  for (let i = 0; i < 900 / 0.05 && !arrived; i++) { t.step(0.05); arrived = t.events.find((q) => q.type === "arrive"); }
  assert.ok(arrived, `着かない（${t.kmh} km/h）`);
  near(arrived.error, 0, 0.5);
});

test("自動運転で停車したあと、手動で戸を閉めて発車できる", () => {
  const { net, e } = straight(5000);
  net.addStation(e, 2000, { len: 60 });
  const t = put(net, "kiha101", e, 200);
  t.setAuto(true);
  for (let i = 0; i < 6000 && !t.doors; i++) t.step(0.05);
  assert.ok(t.doors && t.dwell > 0);
  t.setAuto(false);
  t.setPower(5);
  run(t, 3);
  assert.equal(t.v, 0, "戸が開いたまま動いた");
  assert.equal(t.toggleDoors(), true);
  t.setPower(5);
  run(t, 10);
  assert.ok(t.kmh > 10, `発車しない ${t.kmh}`);
});

test("保安装置と自動運転は、行き止まりの手前で止める", () => {
  for (const auto of [true, false]) {
    const { net, e } = straight(4000);
    const t = put(net, "kiha101", e, 100);
    t.auto = auto;
    t.setBrake(0);
    if (!auto) t.setPower(5);
    run(t, 400);
    assert.ok(t.v < 0.05);
    const gap = e.length - (t.route.locate(t.lead()).s);
    assert.ok(gap > 0.5 && gap < 30, `残り ${gap}`);
    assert.ok(!t.events.some((q) => q.type === "bump"));
  }
});

test("保安装置を切ると車止めに当たって止まる", () => {
  const { net, e } = straight(2000);
  const t = put(net, "kiha101", e, 100);
  t.guard = false;
  t.setPower(5);
  run(t, 200);
  assert.ok(t.events.some((q) => q.type === "bump"));
  assert.equal(t.v, 0);
});

test("前の列車の手前で止まる", () => {
  const { net, e } = straight(5000);
  const a = put(net, "kiha101", e, 3000), b = put(net, "kiha101", e, 200);
  b.auto = true;
  b.setBrake(0);
  run(b, 300, 0.05, [a, b]);
  const gap = a.u + 3000 - a.half - (b.u + 200 + b.half);
  assert.ok(gap > 10 && gap < 60, `間隔 ${gap}`);
});

test("分岐器の向きに従い、折り返して戻れる", () => {
  const { net, e } = straight(1500);
  const from = { edge: e, s: 500, dir: 1 }, to = { x: 760, y: 0, z: 40 };
  const r = net.build(from, to, net.plan(from, to));
  const { node, side } = net.turnouts()[0];
  node.sw[side] = r.edge.id;
  const first = net.at(node, -side)[0];
  const t = put(net, "kiha101", first, 200, 1);
  t.auto = true;
  t.setBrake(0);
  run(t, 120);
  assert.equal(t.route.locate(t.lead()).edge.id, r.edge.id);
  assert.ok(t.v < 0.05);
  assert.ok(t.turnBack());
  run(t, 90);
  assert.equal(t.route.locate(t.lead()).edge.id, first.id);
});

test("走行中に線路を切っても位置が変わらない", () => {
  const { net, e } = straight(1500);
  const t = put(net, "kiha101", e, 700, 2, -1);
  const p = t.route.frame(t.u + 10, {});
  net.split(e, 698);
  t.route.replace(net.lastSplit);
  const q = t.route.frame(t.u + 10, {});
  near(p.x, q.x, 1e-6);
  near(Math.cos(p.th), Math.cos(q.th), 1e-9);
});

test("両数の切り替え: 先頭を変えずに後ろへ延び、つかえるときは前へ延びる", () => {
  const { net, e } = straight(3000, "slab");
  const t = put(net, "e4", e, 1000);
  for (const cab of [1, -1]) {
    t.cab = cab;
    const lead = t.lead();
    t.setUnits(16, t.placeFor(16));
    near(t.lead(), lead, 1e-9, "先頭");
    near(t.length, 402.1, 1e-9);
    assert.equal(t.cars.length, 16);
    near(t.mass, 856000, 1);
    t.setUnits(8, t.placeFor(8));
    near(t.lead(), lead, 1e-9, "先頭");
  }
  // 後ろが行き止まり
  const s = put(net, "e4", e, 110);
  s.setUnits(16, s.placeFor(16));
  assert.ok(s.route.locate(s.u - s.half).s >= 0 && s.route.locate(s.u - s.half).over === 0);
  // 後ろにほかの列車
  const q = put(net, "e4", e, 1500);
  assert.ok(q.placeFor(16, (u, half) => u - half > -120) > 0);
  assert.equal(q.placeFor(16, () => false), null);
  // 線路が足りない
  const short = straight(300, "slab");
  const r = put(short.net, "e4", short.e, 150);
  assert.equal(r.placeFor(16), null);
  near(r.u, 0, 1e-9);
});

test("両数の切り替え: 駅では停止位置に合ったままになる", () => {
  for (const len of [230, 410]) {
    const { net, e } = straight(3000, "slab");
    net.addStation(e, 1500, { name: "駅", len, side: 1 });
    const t = put(net, "e4", e, 1500);
    for (const n of [16, 8]) {
      t.setUnits(n, t.placeFor(n));
      near(t.scan(400).stations[0].d, 0, 1e-6, `${n} 両`);
    }
    near(t.u, 0, 1e-6);
  }
});
