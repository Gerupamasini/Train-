// 既定の路線・構造物の判定・造成の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { defaultLine } from "../../site/sim/js/default-line.js";
import { FORMATION, Ground, natural, structures } from "../../site/sim/js/ground.js";
import { Network } from "../../site/sim/js/network.js";
import { Train } from "../../site/sim/js/train.js";
import { VEHICLES } from "../../site/sim/js/vehicles.js";

const { net, trains } = defaultLine();
const make = (d) => {
  const def = VEHICLES[d.model];
  const t = new Train(net, def, { ...d, edge: net.edges.get(d.edge) });
  t.auto = Boolean(d.auto);
  if (t.auto) t.setBrake(0);
  return t;
};

test("既定の路線は行き止まりがなく、設計値に収まる", () => {
  assert.equal(net.deadEnds().length, 0);
  assert.equal(net.turnouts().length, 2);
  for (const e of net.edges.values()) assert.ok(e.gMax < 0.02 && e.limits.every((l) => l.v >= 40), e.id);
  const names = [...net.stations.values()].map((s) => s.name);
  assert.deepEqual([...new Set(names)].sort(), ["北瑞野", "新瑞野", "瑞野"].sort());
});

test("複線の 2 本は、同じ場所で高架とトンネルに変わる", () => {
  const up = [...net.edges.values()].filter((e) => e.pair === 1), dn = [...net.edges.values()].filter((e) => e.pair === -1);
  assert.equal(up.length, dn.length);
  for (const a of up) {
    const m = a.path.at(a.length / 2, {}), b = dn.find((q) => q.path.nearest(m.x, m.z).d < 5);
    const A = structures(a), B = structures(b);
    assert.deepEqual(A.map((q) => q.type), B.map((q) => q.type));
    A.slice(0, -1).forEach((q, i) => {
      const p = a.path.at(q.s1, {}), r = b.path.at(B[i].s1, {});
      assert.ok(Math.hypot(p.x - r.x, p.z - r.z) < 4.6, `${a.id} の境目がずれている`);
    });
  }
});

test("地面は線路を埋めず、盛土の区間では路盤に届く", () => {
  const g = new Ground();
  g.rebuild(net);
  for (const e of net.edges.values()) {
    for (const q of structures(e)) {
      for (let s = q.s0 + 3; s < q.s1 - 3; s += 37) {
        const p = e.path.at(s, {}), base = p.y - FORMATION[e.kind];
        for (const off of [-2, 0, 2]) {
          const h = g.height(p.x - Math.sin(p.th) * off, p.z + Math.cos(p.th) * off);
          if (q.type === "tunnel") assert.ok(h > p.y + 7, `トンネルの土かぶり ${e.id} ${s}`);
          else assert.ok(h <= base + 1e-6, `線路が埋まる ${e.id} ${s} ${h - base}`);
          if (q.type === "earth") assert.ok(h > base - 0.1, `路盤が浮く ${e.id} ${s} ${h - base}`);
        }
      }
    }
  }
  assert.equal(g.height(-9000, -9000), natural(-9000, -9000));
});

test("自動運転の列車が、止まらず・ぶつからずに走り続ける", () => {
  const list = trains.map(make);
  const arrived = new Map(list.map((t) => [t, []]));
  let fast = 0;
  for (let i = 0; i < 15 * 60 * 20; i++) {
    for (const t of list) {
      t.step(0.05, list);
      assert.ok(t.kmh <= t.limitNow + 2, `${t.model} が制限 ${t.limitNow} で ${t.kmh}`);
    }
    if (i % 200 === 0) {
      for (const a of list) for (const b of list) if (a !== b) for (const q of a.route.items) for (const [x, y] of a.occupied(q.edge)) for (const [u, v] of b.occupied(q.edge)) assert.ok(y < u || v < x, "列車が重なった");
    }
    for (const t of list) for (const e of t.events.splice(0)) {
      if (e.type === "arrive") arrived.get(t).push([e.station.name, e.error]);
      assert.notEqual(e.type, "bump");
      if (t.model === "n700a") fast = Math.max(fast, t.kmh);
    }
  }
  for (const [t, l] of arrived) {
    if (!t.auto) continue;
    assert.ok(l.length >= 2, `${t.model} の到着 ${l.length} 回`);
    assert.ok(l.every(([, e]) => Math.abs(e) < 0.6), `${t.model} の停止位置 ${l.map(([, e]) => e.toFixed(2))}`);
  }
});

test("見通し: 駅が 1 つの周回線でも、一周先の駅が見える", () => {
  const t = make(trains.find((d) => d.model === "e4"));
  const l = t.scan(60000).stations;
  assert.ok(l.some((q) => q.d > 5000), `駅 ${l.map((q) => q.d.toFixed(0))}`);
  assert.ok(l.length < 6);
});

test("保存した路線を読み直すと同じになる。壊れた路線は受け付けない", () => {
  const j = JSON.parse(JSON.stringify(net.toJSON()));
  assert.deepEqual(JSON.parse(JSON.stringify(Network.fromJSON(j).toJSON())), j);
  assert.throws(() => Network.fromJSON({ v: 1, nodes: [["n1", null, 0, 0, 0, 0, {}]], edges: [] }));
  assert.throws(() => Network.fromJSON({}));
});
