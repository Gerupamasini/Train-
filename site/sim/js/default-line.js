// はじめに置いてある路線。画面で引くときと同じ Network の操作で作る。
import { KINDS, Network } from "./network.js";
import { natural } from "./ground.js";

/** pts: [[x, z, y（省略すると地面 + lift）], ...] を順につなぎ、最初に戻る */
function loop(net, kind, pts, { lift = 0.9, radius = null } = {}) {
  const P = pts.map(([x, z, y]) => ({ x, z, y: y ?? natural(x, z) + lift }));
  const edges = [];
  let from = P[0], first = null;
  for (let i = 1; i < P.length; i++) {
    const plan = net.plan(from, P[i], { kind, radius });
    const r = net.build(from, P[i], plan);
    if (!r) throw new Error(`既定の路線を作れません: ${kind} ${i} ${plan?.errors}`);
    edges.push(r.edge);
    first ||= r.start;
    from = r.end;
  }
  const plan = net.plan(from, first, { kind });
  const r = net.build(from, first, plan);
  if (!r) throw new Error(`既定の路線を閉じられません: ${kind} ${plan?.errors} R${plan?.rMin}`);
  edges.push(r.edge);
  return edges;
}

/** 直線 e の [s0, s1] に、横に off (m) 離れた待避線を付ける（右が正） */
function siding(net, e, s0, s1, off) {
  const at = (s) => {
    const p = e.path.at(s);
    return { x: p.x - Math.sin(p.th) * off, y: p.y, z: p.z + Math.cos(p.th) * off };
  };
  const lead = 76;
  const p = at(s0 + lead), q = at(s1 - lead);
  const mid = net.build(p, q, net.plan(p, q, { kind: e.kind }));
  const A = { edge: e, s: s0, dir: 1 };
  const a = net.build(A, mid.start, net.plan(A, mid.start, { kind: e.kind }));
  // 切ったあとの後ろ側の線路につなぐ
  const rest = net.edges.get(net.lastSplit.second);
  const B = { edge: rest, s: s1 - s0, dir: -1 };
  const plan = net.plan(B, mid.end, { kind: e.kind });
  const b = net.build(B, mid.end, plan);
  if (!a || !b) throw new Error(`待避線を作れません: ${plan?.errors}`);
  return { side: mid.edge, main: net.edges.get(net.lastSplit.first) };
}

/** 路線と、はじめに置く列車を返す */
export function defaultLine() {
  const net = new Network();
  // 在来線: 盆地をひと回りする単線
  const C = loop(net, "narrow", [
    [1320, 44], [460, 44], [-60, -390], [460, -960], [1240, -960], [1900, -740], [2240, -120], [1930, 380],
  ]);
  const home = net.addStation(C[0], 470, { name: "瑞野", len: 90, side: -1 });
  const N = siding(net, C[3], 170, 560, -4.2);
  net.addStation(N.main, N.main.length / 2, { name: "北瑞野", len: 64, side: 1 });
  // 新幹線: 半径 4 km の複線。平野は高架、山はトンネル
  const y = 11.5;
  const S = loop(net, "slab", [[-700, 0, y], [2700, 0, y], [6700, 4000, y + 14], [2700, 8000, y + 22], [-700, 8000, y + 22], [-4700, 4000, y + 14]]);
  const T = S.map((e) => net.parallel(e, 1));
  const at = 1600;
  net.addStation(S[0], at, { name: "新瑞野", len: 230, side: -1 });
  net.addStation(T[0], at, { name: "新瑞野", len: 230, side: 1 });
  return {
    net,
    trains: [
      { model: "kiha101", variant: "aterazawa", units: 2, edge: home.edge, s: home.s, dir: 1, auto: true },
      { model: "kiha101", variant: "kiha100", units: 2, edge: N.side.id, s: N.side.length / 2, dir: 1 },
      { model: "e4", variant: "toki", units: 8, edge: S[0].id, s: at, dir: 1, auto: true },
      { model: "n700a", variant: "g", units: 2, edge: T[0].id, s: at + 900, dir: -1, auto: true },
    ],
  };
}

export { KINDS };
