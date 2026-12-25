// 実在の路線（上越新幹線 越後湯沢〜浦佐・ガーラ湯沢）のデータと走行の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { inTunnel, setTerrain, structureAt } from "../../site/sim/js/ground.js";
import { Network } from "../../site/sim/js/network.js";
import { RealTerrain } from "../../site/sim/js/terrain.js";
import { Train } from "../../site/sim/js/train.js";
import { VEHICLES } from "../../site/sim/js/vehicles.js";

const root = new URL("../../", import.meta.url), dir = new URL("site/sim/routes/joetsu/", root);
const json = (f) => JSON.parse(readFileSync(new URL(f, dir)));
const bin = (f) => new Uint8Array(gunzipSync(readFileSync(new URL(f, dir))));
const route = json("route.json"), land = json("land.json"), scenery = json("scenery.json");
const terrain = new RealTerrain(land.height, bin("height.bin.gz"), { ...land.cover, data: bin("cover.bin.gz") });
setTerrain(terrain);
const open = () => Network.fromJSON(json("route.json").net);
const net = open();
const near = (a, b, eps, msg) => assert.ok(Math.abs(a - b) <= eps, `${msg || ""} ${a} != ${b} (±${eps})`);
const stop = (name, kind) => [...net.stations.values()].find((s) => s.name === name && net.edges.get(s.edge).kind === kind);
const at = (st) => net.edges.get(st.edge).path.at(st.s, {});

const load = (d, n = net) => {
  const t = new Train(n, VEHICLES[d.model], { ...d, edge: n.edges.get(d.edge) });
  assert.ok(t.fitsTrack(), d.model);
  t.setAuto(true);
  return t;
};
/** until(列車の出来事) が真になるまで走らせ、秒数を返す */
const ride = (t, max, until) => {
  for (let k = 0; k < max * 10; k++) {
    t.step(0.1, []);
    for (const e of t.events.splice(0)) if (until(e, k / 10)) return k / 10;
  }
  assert.fail(`${max} 秒走っても着かない`);
};

test("駅の標高が資料と合う", () => {
  near(at(stop("越後湯沢", "slab")).y, 367.6, 0.1, "越後湯沢");
  near(at(stop("ガーラ湯沢", "slab")).y, 350.4, 0.1, "ガーラ湯沢");
  near(at(stop("浦佐", "slab")).y, 130.3, 0.1, "浦佐");
});

test("本線の曲線は R4000 以上、勾配は 20‰ 以下", () => {
  let n = 0;
  for (const e of net.edges.values()) {
    if (e.speed !== 275) continue;
    n++;
    for (let s = 0; s <= e.length; s += 20) {
      const f = e.path.at(s, {});
      assert.ok(Math.abs(f.k) < 1 / 3950, `${e.id} ${s} R${1 / f.k}`);
      assert.ok(Math.abs(f.g) < 0.0201, `${e.id} ${s} ${f.g}`);
    }
  }
  assert.ok(n >= 2);
});

test("上下線の間隔は 4.3 m、高さは同じ（複線トンネルの左右がすき間なく合う）", () => {
  const main = [...net.edges.values()].filter((e) => e.speed === 275), pts = [];
  for (const e of main) if (e.pair < 0) for (let s = 0; s <= e.length; s += 2) pts.push({ ...e.path.at(s, {}) });
  const cell = (x, z) => `${Math.floor(x / 20)},${Math.floor(z / 20)}`, map = new Map();
  for (const p of pts) (map.get(cell(p.x, p.z)) || map.set(cell(p.x, p.z), []).get(cell(p.x, p.z))).push(p);
  let n = 0;
  for (const e of main) {
    if (e.pair < 0) continue;
    for (let s = 5; s < e.length; s += 100) {
      const f = e.path.at(s, {}), c = Math.cos(f.th), d = Math.sin(f.th);
      let best = null;
      for (const i of [-20, 0, 20]) for (const j of [-20, 0, 20]) for (const p of map.get(cell(f.x + i, f.z + j)) || []) {
        const al = c * (p.x - f.x) + d * (p.z - f.z);
        if (Math.abs(al) <= 1.01) best = { o: -d * (p.x - f.x) + c * (p.z - f.z), y: p.y - f.y - f.g * al };
      }
      if (!best) continue;
      n++;
      near(best.o, 4.3, 0.01, `${e.id} ${s} 間隔`);
      near(best.y, 0, 0.01, `${e.id} ${s} 高さ`);
    }
  }
  assert.ok(n > 300, `${n}`);
});

test("線路は途中で途切れず、つなぎ目に段差や折れがない", () => {
  let off = 0;
  for (const e of net.edges.values()) {
    const b = net.nodes.get(e.b), p = e.path.at(e.length, {});
    const turn = Math.abs(Math.sin((p.th - (b.th + (e.bSide > 0 ? Math.PI : 0))) / 2)) * 2;
    if (Math.hypot(p.x - b.x, p.z - b.z) > 0.05 || Math.abs(p.y - b.y) > 0.01 || turn > 0.002) off++;
  }
  assert.ok(off <= 1, `ずれ ${off} か所`); // トンネルの中の折り返し線の 1 か所だけは、ごく小さなずれを許す
});

test("構造物と地形が食い違わない: トンネルは地中、高架は地上、駅前広場は地図の高さ", () => {
  let deck = 0, deckLow = 0, tun = 0, tunOut = 0;
  for (const e of net.edges.values()) {
    if (e.speed !== 275) continue;
    for (let s = 5; s < e.length; s += 25) {
      const f = e.path.at(s, {}), g = terrain.height(f.x, f.z), { type } = structureAt(e, s);
      if (type === "deck") deck++, (deckLow += g > f.y - 1);
      else if (inTunnel(type)) tun++, (tunOut += g < f.y + 4);
    }
  }
  assert.ok(deck > 100 && deckLow / deck < 0.05, `高架が地面に埋まる ${deckLow}/${deck}`);
  assert.ok(tun > 500 && tunOut / tun < 0.05, `トンネルが地面から出る ${tunOut}/${tun}`);
  const f = at(stop("越後湯沢", "slab"));
  // 駅の西 45 m（広場）と東 100 m（東口）の地盤
  const h = (o) => terrain.height(f.x - Math.sin(f.th) * o, f.z + Math.cos(f.th) * o);
  const w = [h(-50), h(50)].sort((a, b) => a - b);
  assert.ok(w[1] > 358 && w[1] < 363 && w[0] < 357, `西 / 東 ${w}`);
});

test("置いてある部品の GLB がすべてあり、軽量版もある", () => {
  assert.ok(scenery.length > 80);
  for (const q of scenery) {
    for (const lod of ["", "_lod1"]) assert.ok(existsSync(new URL(`models/${q.model}/game/${q.model}_${q.key}${lod}.glb`, root)), q.key + lod);
    assert.ok(q.near < q.far && q.r > 0 && [q.x, q.y, q.z].every(Number.isFinite), q.key);
  }
  for (const k of ["yuzawa", "yuzawa_east", "gala", "urasa"]) assert.ok(scenery.some((q) => q.key === k), k);
});

test("とき: 越後湯沢から浦佐まで 29.7 km を走り、停止位置に止まる", () => {
  const t = load(route.trains[0]);
  const sec = ride(t, 1200, (e) => e.type === "arrive" && e.station.name === "浦佐" && (near(e.error, 0, 0.5), true));
  near(t.odo / 1000, 29.7, 0.2, "距離 km");
  assert.ok(sec > 480 && sec < 780, `所要 ${sec} 秒`);
});

test("ガーラ湯沢の列車は、支線の急な下り坂を上って越後湯沢に着く", () => {
  const t = load(route.trains[1]);
  ride(t, 600, (e) => e.type === "arrive" && e.station.name === "越後湯沢");
  near(t.odo / 1000, 1.85, 0.12, "距離 km");
});

test("普通列車は終端で折り返して戻ってくる", () => {
  const n = open(), t = load(route.trains[3], n);
  assert.ok(t.shuttle && t.toJSON().shuttle);
  const seen = [];
  ride(t, 3000, (e) => e.type === "arrive" && (seen.push(e.station.name), seen.filter((q) => q === "浦佐").length === 2));
  assert.deepEqual([...new Set(seen)], ["越後湯沢", "石打", "塩沢", "六日町", "浦佐"]);
});
