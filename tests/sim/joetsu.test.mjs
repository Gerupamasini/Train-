// 実在の路線（上越新幹線 大宮〜新潟・ガーラ湯沢）のデータと走行の確認。  node --test tests/sim/*.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { inTunnel, setTerrain, structureAt } from "../../site/sim/js/ground.js";
import { Network } from "../../site/sim/js/network.js";
import { RealTerrain } from "../../site/sim/js/terrain.js";
import { Train } from "../../site/sim/js/train.js";
import { Signals } from "../../site/sim/js/signals.js";
import { relocate } from "../../site/sim/js/relocate.js";
import { along, bounds, project, stations, through, trace } from "../../site/sim/js/map-data.js";
import { VEHICLES } from "../../site/sim/js/vehicles.js";

const root = new URL("../../", import.meta.url), dir = new URL("site/sim/routes/joetsu/", root);
const json = (f) => JSON.parse(readFileSync(new URL(f, dir)));
const bin = (f) => new Uint8Array(gunzipSync(readFileSync(new URL(f, dir))));
const route = json("route.json"), land = json("land.json"), scenery = json("scenery.json"), city = json("city.json"), map = json("map.json");
const terrain = new RealTerrain(land, async (name) => bin(`land/${name}.bin.gz`));
await Promise.all(terrain.sheets.map((s) => terrain.load(s)));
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
/** 路線の列車を全部置く */
const all = () => {
  const n = open(), S = new Signals(), trains = route.trains.map((d) => Object.assign(load(d, n), { signals: S }));
  let now = 0;
  const step = (dt) => {
    S.now = now += dt;
    for (const t of trains) t.step(dt, trains);
    S.step(trains);
  };
  return { n, S, trains, step };
};
/** 大宮〜新潟の本線（複線の相手がある線路。両端の駅の先の、車両基地などへの線は除く） */
const main = (() => {
  const s = ["大宮", "新潟"].map((n) => at(stop(n, "slab")));
  return [...net.edges.values()].filter((e) => {
    const p = e.path.at(e.length / 2, {});
    return e.kind === "slab" && e.pair && p.z < s[0].z - 700 && p.x < s[1].x - 300;
  });
})();
/** until(列車の出来事) が真になるまで走らせ、秒数を返す */
const ride = (t, max, until) => {
  for (let k = 0; k < max * 10; k++) {
    t.step(0.1, []);
    for (const e of t.events.splice(0)) if (until(e, k / 10)) return k / 10;
  }
  assert.fail(`${max} 秒走っても着かない`);
};

test("駅の順・距離・標高が資料と合う", () => {
  // 実キロ（大宮から）と、駅のレール面の標高。越後湯沢・ガーラ湯沢・浦佐は駅の標高の資料、ほかは地形と高架の高さからの推定
  const line = trace(through(net, main.find((e) => e.pair > 0))), list = along(line, stations(net)).filter((q) => q.u !== null);
  assert.deepEqual(list.map((q) => q.name), ["大宮", "熊谷", "本庄早稲田", "高崎", "上毛高原", "越後湯沢", "浦佐", "長岡", "燕三条", "新潟"]);
  for (const [n, y] of [["越後湯沢", 367.6], ["浦佐", 130.3]]) near(list.find((q) => q.name === n).y, y, 0.1, `地図の ${n} の標高`);
  const at0 = list[0].u, want = { 熊谷: 36.5, 高崎: 77.3, 上毛高原: 119.1, 越後湯沢: 151.2, 浦佐: 181, 長岡: 213.9, 燕三条: 237.4, 新潟: 269.5 };
  for (const q of list) if (want[q.name]) near((q.u - at0) / 1000, want[q.name], 0.4, q.name);
  near(at(stop("越後湯沢", "slab")).y, 367.6, 0.1, "越後湯沢");
  near(at(stop("ガーラ湯沢", "slab")).y, 350.4, 0.1, "ガーラ湯沢");
  near(at(stop("浦佐", "slab")).y, 130.3, 0.1, "浦佐");
  near(Math.max(...line.y), 583.6, 2, "大清水トンネルのいちばん高い所");
  assert.ok(!line.loop && line.tun.length >= 15);
});

test("本線の急な曲線はごくわずかで、速く走る区間の曲線はゆるい。勾配は 20‰ 以下", () => {
  // 大宮のすぐ北と中山トンネルの迂回部、新潟の手前には、実物でも急な曲線がある
  let n = 0, tight = 0, all = 0;
  for (const e of main) {
    n++;
    for (let s = 0; s <= e.length; s += 20) {
      const f = e.path.at(s, {});
      all++;
      tight += Math.abs(f.k) > 1 / 3900;
      assert.ok(Math.abs(f.k) < 1 / 590, `${e.id} ${s} R${1 / f.k}`);
      assert.ok(Math.abs(f.g) < 0.0201, `${e.id} ${s} ${f.g}`);
    }
    for (const l of e.limits) if (l.v >= 240) for (let s = l.s0 + 1; s < l.s1; s += 50) assert.ok(Math.abs(e.path.at(s, {}).k) < 1 / 2400, `${e.id} ${s} ${l.v} km/h の曲線`);
  }
  assert.ok(n > 20 && tight / all < 0.05, `急な曲線 ${tight}/${all}`);
});

test("上下線の間隔は 4.3 m、高さは同じ（複線トンネルの左右がすき間なく合う）", () => {
  const pts = [];
  for (const e of main) if (e.pair < 0) for (let s = 0; s <= e.length; s += 5) pts.push({ ...e.path.at(s, {}) });
  const cell = (x, z) => `${Math.floor(x / 20)},${Math.floor(z / 20)}`, map = new Map();
  for (const p of pts) (map.get(cell(p.x, p.z)) || map.set(cell(p.x, p.z), []).get(cell(p.x, p.z))).push(p);
  let n = 0;
  for (const e of main) {
    if (e.pair < 0) continue;
    for (let s = 5; s < e.length; s += 400) {
      const f = e.path.at(s, {}), c = Math.cos(f.th), d = Math.sin(f.th);
      let best = null;
      for (const i of [-20, 0, 20]) for (const j of [-20, 0, 20]) for (const p of map.get(cell(f.x + i, f.z + j)) || []) {
        const al = c * (p.x - f.x) + d * (p.z - f.z);
        if (Math.abs(al) <= 2.51) best = { o: -d * (p.x - f.x) + c * (p.z - f.z), y: p.y - f.y - f.g * al };
      }
      if (!best) continue;
      n++;
      near(best.o, 4.3, 0.02, `${e.id} ${s} 間隔`);
      near(best.y, 0, 0.03, `${e.id} ${s} 高さ`);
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
  for (const e of main) {
    for (let s = 5; s < e.length; s += 60) {
      const f = e.path.at(s, {}), g = terrain.height(f.x, f.z), { type } = structureAt(e, s);
      if (type === "deck" || type === "viaduct") deck++, (deckLow += g > f.y - 1);
      else if (inTunnel(type)) tun++, (tunOut += g < f.y + 4);
    }
  }
  assert.ok(deck > 2000 && deckLow / deck < 0.02, `高架が地面に埋まる ${deckLow}/${deck}`);
  assert.ok(tun > 2000 && tunOut / tun < 0.03, `トンネルが地面から出る ${tunOut}/${tun}`);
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
  for (const k of ["yuzawa", "yuzawa_east", "gala", "urasa", "omiya", "kumagaya", "honjo", "takasaki", "jomo", "nagaoka", "tsubame", "niigata"]) assert.ok(scenery.some((q) => q.key === k), k);
});

test("地形・写真・建物・地図のファイルが、一覧のとおりにそろっている", () => {
  for (const L of land.photo) for (const [i, j] of L.tiles) assert.ok(existsSync(new URL(`photo/${L.size}/${i}_${j}.webp`, dir)), `${L.size}/${i}_${j}`);
  for (const [i, j] of city.tiles) assert.ok(existsSync(new URL(`city/${i}_${j}.bin.gz`, dir)), `city ${i}_${j}`);
  for (const q of map.images) assert.ok(existsSync(new URL(q.file, dir)), q.file);
  // 線路に沿って、細かい地形・写真・地図の図がとぎれない
  const has = new Set(land.near.tiles.map((t) => t.join())), photo = new Set(land.photo[0].tiles.map((t) => t.join())), n = land.near.size, im = map.images[1];
  for (const e of main) for (let s = 0; s < e.length; s += 200) {
    const f = e.path.at(s, {}), { type } = structureAt(e, s);
    assert.ok(f.x > im.x && f.z > im.z && f.x < im.x + 2133 * im.mpp && f.z < im.z + 4200 * im.mpp, `地図の外 ${e.id} ${s}`);
    if (inTunnel(type)) continue;
    assert.ok(has.has([Math.floor(f.x / n), Math.floor(f.z / n)].join()), `細かい地形がない ${e.id} ${s}`);
    assert.ok(photo.has([Math.floor(f.x / 1024), Math.floor(f.z / 1024)].join()), `写真がない ${e.id} ${s}`);
  }
  const b = bounds(net);
  for (const q of map.places) if (q.t === "station") assert.ok(q.x > b.x0 - 9500 && q.x < b.x1 + 9500 && q.z > b.z0 - 9500 && q.z < b.z1 + 9500, q.n);
});

test("地形は、まわりの分だけを読み、離れたら捨てる", async () => {
  const t = new RealTerrain(land, async (name) => bin(`land/${name}.bin.gz`));
  const p = { x: 0, z: 0, far: 9000, near: 3000 };
  let k = 0;
  while (t.want([p]) > 0 && k++ < 100) await Promise.all(t.sheets.filter((s) => s.state === 1).map((s) => s.job));
  assert.ok(t.ready(0, 0) && t.sheets.filter((s) => s.state === 2).length < t.sheets.length / 4);
  near(t.height(30, -40), terrain.height(30, -40), 1e-9, "読んだ所の高さ");
  t.want([{ ...p, z: 90000 }]);
  assert.ok(!t.ready(0, 0) && t.levels.every((L) => L.map.size === 0 || L.size > 0));
});

test("とき: 越後湯沢から浦佐まで 29.7 km を走り、停止位置に止まる", () => {
  const t = load(route.trains[4]);
  const sec = ride(t, 1200, (e) => e.type === "arrive" && e.station.name === "浦佐" && (near(e.error, 0, 0.5), true));
  near(t.odo / 1000, 29.7, 0.2, "距離 km");
  assert.ok(sec > 480 && sec < 780, `所要 ${sec} 秒`);
});

test("ガーラ湯沢の列車は、支線の急な下り坂を上って越後湯沢に着く", () => {
  const t = load(route.trains[12]);
  ride(t, 600, (e) => e.type === "arrive" && e.station.name === "越後湯沢");
  near(t.odo / 1000, 1.85, 0.12, "距離 km");
});

test("普通列車は終端で折り返して戻ってくる", () => {
  const n = open(), t = load(route.trains[13], n);
  assert.ok(t.shuttle && t.toJSON().shuttle);
  const seen = [];
  ride(t, 3000, (e) => e.type === "arrive" && (seen.push(e.station.name), seen.filter((q) => q === "浦佐").length === 2));
  assert.deepEqual([...new Set(seen)], ["越後湯沢", "石打", "塩沢", "六日町", "浦佐"]);
});

test("全部の列車が 1 時間、重ならずに走り、停車駅にだけ止まる", () => {
  const { trains, step } = all(), hit = (a, b) => a.some(([e, p, q]) => b.some(([f, r, s]) => e === f && p < s && q > r));
  const calls = new Map(trains.map((t) => [t, []]));
  for (let k = 0; k < 3600 / 0.2; k++) {
    step(0.2);
    for (const t of trains) for (const e of t.events.splice(0)) {
      assert.notEqual(e.type, "bump");
      if (e.type === "arrive") calls.get(t).push(e.station.name);
    }
    if (k % 50 === 0) trains.forEach((t, i) => trains.slice(i + 1).forEach((o) => assert.ok(!hit(t.spans(), o.spans()), `重なり ${t.service} ${o.service} ${k / 5} 秒`)));
  }
  for (const [t, l] of calls) {
    assert.ok(l.length >= 2, `${t.service} ${l}`);
    for (const n of l) assert.ok(t.stopsAt(n), `${t.service} が ${n} に停車`);
  }
});

test("表示のために先を見るだけでは、進路を開かない", () => {
  const { S, trains } = all();
  trains[0].scan(120000);
  assert.equal(S.open.size, 0);
});

test("列車を駅へ移す: 向きと停止位置が合い、そこから発車できる", () => {
  const { n, S, trains, step } = all(), t = trains[0], f = {};
  for (const name of ["新潟", "上毛高原", "熊谷", "ガーラ湯沢", "長岡", "大宮"]) {
    const r = relocate(n, trains, S, t, name);
    assert.equal(typeof r, "object", `${name}: ${r}`);
    const l = t.route.locate(t.u), st = n.stationsOn(l.edge).find((q) => q.name === name);
    assert.ok(st && Math.abs(st.s - l.s) < 0.01 && t.v === 0 && t.doors, name);
    assert.ok(n.flows(l.edge, l.dir * t.heading), `${name} の向き`);
    if (st.turn) assert.equal(l.dir * t.heading, -st.turn, `${name}（終点）では、出発する向き`);
    const o = t.odo;
    for (let k = 0; k < 5 * 300 && Math.abs(t.odo - o) < 300; k++) step(0.2);
    assert.ok(Math.abs(t.odo - o) > 200, `${name} から発車しない`);
    t.route.frame(t.lead(), f);
    assert.ok(Number.isFinite(f.x));
  }
  assert.match(relocate(n, trains, S, t, "塩沢"), /線路がありません/);
  assert.match(relocate(n, trains, S, trains[13], "高崎"), /線路がありません/);
});

test("地図の通しの経路に、すべての新幹線の列車と、地面の縦断が乗る", () => {
  const line = trace(through(net, main[0])), g = map.ground;
  for (const d of route.trains.slice(0, 12)) {
    const p = net.edges.get(d.edge).path.at(d.s, {});
    assert.ok(project(line, p.x, p.z).d < 60, d.service);
  }
  // 駅の副本線は本線の経路、本線の下をくぐるガーラ湯沢支線は支線の経路になる
  const ends = (e) => along(trace(through(net, e)), stations(net)).filter((q) => q.u !== null).map((q) => q.name);
  for (const name of ["大宮", "高崎", "新潟"]) for (const st of net.stations.values()) if (st.name === name) assert.ok(ends(net.edges.get(st.edge)).includes("長岡"), `${name} ${st.id}`);
  const gala = load(route.trains[12]);
  for (let u = 0; u < 1500; u += 100) {
    gala.route.reach(u);
    const e = gala.route.locate(u).edge;
    assert.ok(ends(e).includes("ガーラ湯沢"), `支線 ${e.id}`);
  }
  let over = 0, under = 0;
  for (let i = 0; i < g.p.length; i += 30) {
    const q = project(line, g.p[i], g.p[i + 1]);
    assert.ok(q.d < 6, `${i} ${q.d}`);
    if (line.tun.some(([a, b]) => q.u > a + 200 && q.u < b - 200)) g.p[i + 2] / 10 > line.y[q.i] + 3 ? over++ : under++;
  }
  assert.ok(over > 80 && under < 3, `トンネルの上の地面 ${over} / ${under}`);
});
