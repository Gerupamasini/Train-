// 列車を別の駅のホームへ移す（描画に依存しない）
import { Route } from "./train.js";
import { fits } from "./vehicles.js";

/** 同じ線路の上の範囲どうしが重なるか（2 m のゆとりをみる） */
export function overlap(a, b) {
  return a.some(([p, q]) => b.some(([r, s]) => p < s + 2 && q > r - 2));
}

/**
 * 列車 t を駅 name のホームへ移す。いまと同じ向きに走れるホームを先に選ぶ（終点では、出発する向き）。編成の前後は変えない。
 * near: 同じ名前の駅がいくつもあるときの、目当ての点。移せたら {turned: 向きが変わったか}、できなければ理由の文字列を返す
 */
export function relocate(net, trains, signals, t, name, near = null) {
  const was = { route: t.route, u: t.u, cab: t.cab }, l = t.route.locate(t.u), way = l.dir * t.heading;
  const f = {}, spots = [];
  let fit = false, long = false;
  for (const st of net.stations.values()) {
    const e = net.edges.get(st.edge);
    if (st.name !== name || !e || !fits(t.def, e.kind)) continue;
    e.path.at(st.s, f);
    if (near && Math.hypot(f.x - near.x, f.z - near.z) > 1500) continue;
    fit = true;
    for (const d of [way, -way]) if (net.flows(e, d)) spots.push({ st, e, d, bad: (st.turn === d ? 8 : 0) + (d === way ? 0 : 4) + (t.length > st.len ? 2 : 0) - Math.min(...e.limits.map((q) => q.v)) / 1000 });
  }
  if (!fit) return `${name}には、${t.def.name}の入れる線路がありません`;
  spots.sort((a, b) => a.bad - b.bad);
  for (const { st, e, d } of spots) {
    t.route = new Route(net, e, st.s, l.dir);
    t.u = 0;
    if (!t.fitsTrack()) continue;
    long = true;
    t.route.trim(-t.half, t.half);
    const at = t.spans();
    if (trains.some((o) => o !== t && t.route.items.some((q) => overlap(t.occupied(q.edge), o.occupied(q.edge)))) || signals.taken(at, t)) continue;
    signals.open.delete(t);
    t.arriveAt(st, d);
    return { turned: d !== way };
  }
  Object.assign(t, was);
  return long ? `${name}のホームは、ほかの列車でふさがっています` : `${name}には、${t.units} 両の入る線路がありません`;
}
