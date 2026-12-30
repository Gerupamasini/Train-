// 線路のネットワーク（描画に依存しない）
//
// 節点 node : {id, x, y, z, th, g}。接線の向き th と勾配 g を持つ「継ぎ目」。
// 線路 edge : 節点 a から b へ。aSide / bSide は節点のどちら側に付くか（+1 = th の向き、-1 = 逆向き）。
// 列車は節点に入ると、反対側に付いている線路へ進む。反対側に 2 本以上あれば、そこが分岐器で、
// node.sw[側] に選ばれている線路の id を持つ。

import {
  Path, G, bend, bendThenLine, connect, curveTo, endPose, gradeProfile, maxCurvature, offsetSegs, reverseSegs, splitGrades, splitSegs, totalLength, wrap,
} from "./curve.js";

/** 軌間・構造ごとの設計値。cantMax と cantDef（許容不足カント）は mm */
export const KINDS = {
  narrow: {
    name: "在来線", detail: "狭軌 1,067 mm・非電化・バラスト", gauge: 1.067, base: 1067, kit: "narrow", electric: false,
    speed: 95, cantMax: 105, cantDef: 60, rMin: 160, rTurnout: 180, spacing: 3.8, rv: 3000, gMax: 0.033, easeMin: 20, joints: 25,
  },
  standard: {
    name: "新幹線（バラスト）", detail: "標準軌 1,435 mm・交流電化・バラスト", gauge: 1.435, base: 1500, kit: "standard", electric: true,
    speed: 285, cantMax: 180, cantDef: 100, rMin: 400, rTurnout: 500, spacing: 4.3, rv: 10000, gMax: 0.035, easeMin: 40, joints: 0,
  },
  slab: {
    name: "新幹線（スラブ）", detail: "標準軌 1,435 mm・交流電化・スラブ軌道", gauge: 1.435, base: 1500, kit: "slab", electric: true,
    speed: 300, cantMax: 180, cantDef: 100, rMin: 400, rTurnout: 500, spacing: 4.3, rv: 10000, gMax: 0.035, easeMin: 40, joints: 0,
  },
};

const round5 = (v) => Math.floor(v / 5) * 5;

/** 曲率 k のところのカント (m)。設計速度の 7 割を均衡させ、上限で頭打ち */
export function cantFor(kind, k) {
  const K = KINDS[kind];
  const v = K.speed / 3.6;
  return Math.min(K.cantMax / 1000, (0.7 * (K.base / 1000) * v * v * k) / G);
}

/** 曲率 k・カント c (m) のところの制限速度 (km/h)。許容不足カントから決まる */
export function speedLimit(kind, k, c) {
  const K = KINDS[kind];
  if (k < 1e-6) return K.speed;
  const v = Math.sqrt((G * (c + K.cantDef / 1000)) / ((K.base / 1000) * k)) * 3.6;
  return Math.min(K.speed, round5(v));
}

/** 緩和曲線の長さ (m): カントの逓減（1/600 以下）と、カントの変化の速さから */
export function easeFor(kind) {
  const K = KINDS[kind];
  return (k) => {
    if (k < 1e-7) return 0;
    const c = cantFor(kind, k);
    const v = speedLimit(kind, k, c) / 3.6;
    return Math.max(K.easeMin, 600 * c, c * 1000 * 0.0081 * v * 3.6);
  };
}

const NONE = Object.freeze([]);

/** 高架橋の床版の、線路 e の s での [左, 右]（-1 は高欄のある端） */
export function deckAt(e, s) {
  const l = e.deck;
  if (!l?.length || s < l[0][0] - 1e-6 || s > l[l.length - 1][0] + 1e-6) return [-1, -1];
  let a = 0, b = l.length - 1;
  while (b - a > 1) {
    const m = (a + b) >> 1;
    if (l[m][0] <= s) a = m;
    else b = m;
  }
  const p = l[a], q = l[b], u = q[0] > p[0] ? Math.min(1, Math.max(0, (s - p[0]) / (q[0] - p[0]))) : 0;
  return [1, 2].map((i) => (p[i] < 0 || q[i] < 0 ? (u < 0.5 ? p[i] : q[i]) : p[i] + (q[i] - p[i]) * u));
}

export class Network {
  constructor() {
    this.nodes = new Map();
    this.edges = new Map();
    this.stations = new Map();
    this.signals = []; // 自動運転の列車を待たせる所と、開く進路（signals.js）
    this.seq = 1;
    this.version = 0;
  }

  // ---- 基本操作 ----

  _id(p) {
    return p + this.seq++;
  }

  addNode(p) {
    const n = { id: this._id("n"), x: p.x, y: p.y, z: p.z, th: wrap(p.th), g: p.g ?? 0, sw: {} };
    this.nodes.set(n.id, n);
    return n;
  }

  /** 節点の片側に付いている線路（id 順）。返した配列は書き換えない */
  at(node, side) {
    if (this._adjV !== this.version || this._adjN !== this.edges.size) {
      this._adjV = this.version;
      this._adjN = this.edges.size;
      this._adj = new Map();
      for (const e of this.edges.values()) for (const [n, s] of [[e.a, e.aSide], [e.b, e.bSide]]) {
        const k = n + (s > 0 ? "+" : "-"), l = this._adj.get(k);
        if (l) l.push(e);
        else this._adj.set(k, [e]);
      }
    }
    return this._adj.get(node.id + (side > 0 ? "+" : "-")) || NONE;
  }

  /** 線路 e にある駅。返した配列は書き換えない */
  stationsOn(e) {
    if (!this._st) {
      this._st = new Map();
      for (const s of this.stations.values()) this._st.set(s.edge, [...(this._st.get(s.edge) || []), s]);
    }
    return this._st.get(e.id) || NONE;
  }

  /** 線路 e にある信号。返した配列は書き換えない */
  signalsOn(e) {
    if (!this._sg) {
      this._sg = new Map();
      for (const s of this.signals) this._sg.set(s.edge, [...(this._sg.get(s.edge) || []), s]);
    }
    return this._sg.get(e.id) || NONE;
  }

  /**
   * 線路 e を dir の向きに走ってよいか。複線は左側通行（相手の線路が右に見える向き）。待避線や駅の構内のように相手のない線路では、
   * その先 (reach m まで) で複線の正しい向きに出られるかを見る。単線ではどちらへも走れる
   */
  flows(e, dir, reach = 4000) {
    if (e.pair) return e.pair * dir > 0;
    const seen = new Set([e]), todo = [[e, dir, 0]];
    let any = false;
    while (todo.length) {
      const [q, d, far] = todo.pop();
      const node = this.nodes.get(d > 0 ? q.b : q.a), side = -(d > 0 ? q.bSide : q.aSide);
      for (const n of this.at(node, side)) {
        const nd = n.a === node.id && n.aSide === side ? 1 : -1;
        if (n.pair) {
          any = true;
          if (n.pair * nd > 0) return true;
        } else if (!seen.has(n) && far < reach) {
          seen.add(n);
          todo.push([n, nd, far + n.length]);
        }
      }
    }
    return !any;
  }

  removeStation(id) {
    this.stations.delete(id);
    this._st = null;
  }

  degree(node) {
    return this.at(node, 1).length + this.at(node, -1).length;
  }

  /** side 側へ出ていく向きの姿勢 */
  exitPose(node, side) {
    return { x: node.x, y: node.y, z: node.z, th: side > 0 ? node.th : wrap(node.th + Math.PI), g: node.g * side };
  }

  /**
   * 線路を張る。a から side 側へ出て segs をたどり、b に着く。
   * turnout: 分岐側（カントなし・電車線の柱なし）、pair: 複線の相手がいる側（+1 右 / -1 左 / 0 なし）
   * structure: "auto" / 種類 / [[s0, s1, 種類, 架線柱なし], ...]（ground.js の structures）、speed: 線路の最高速度 (km/h。省略すると種類ごとの値)
   * zones: [[s0, s1, 速度], ...] 区間ごとの最高速度
   * deck: [[s, 左, 右], ...] 高架橋の床版の、線路の中心から左右の端まで（-1 は高欄のある端）。点の間は直線でつなぐ
   * spans: [[s0, s1, [橋脚の位置, ...]], ...] 川や谷を渡る、径間の長い桁の区間
   * sup: [[s, 種類], ...] 電線の支持点（track-view.js の _supports）
   */
  addEdge(a, aSide, b, bSide, segs, opt = {}) {
    const e = {
      id: opt.id || this._id("e"), a: a.id, b: b.id, aSide, bSide, segs, kind: opt.kind || "narrow", turnout: Boolean(opt.turnout), pair: opt.pair || 0,
      grades: opt.grades || null, structure: opt.structure || "auto", speed: opt.speed || 0, zones: opt.zones || null, deck: opt.deck || null, sup: opt.sup || null, spans: opt.spans || null,
    };
    this.edges.set(e.id, e);
    this._path(e);
    for (const [n, s] of [[a, aSide], [b, bSide]]) if (!n.sw[s] || !this.edges.has(n.sw[s])) n.sw[s] = e.id;
    this.version++;
    this._st = null;
    return e;
  }

  _path(e) {
    const a = this.nodes.get(e.a), b = this.nodes.get(e.b), K = KINDS[e.kind];
    const p = this.exitPose(a, e.aSide);
    const L = totalLength(e.segs);
    if (!e.grades) {
      e.grades = gradeProfile(b.y - a.y, L, p.g, -b.g * e.bSide, K.rv);
    }
    e.path = new Path(p, e.segs, e.grades, { end: b, gauge: K.gauge, cant: e.turnout ? () => 0 : (k) => cantFor(e.kind, k) });
    e.length = e.path.length;
    e.kMax = maxCurvature(e.segs);
    e.gMax = Math.max(...e.grades.map((g) => Math.max(Math.abs(g.g0), Math.abs(g.g1))));
    e.limits = this._limits(e);
    // 節点を作り直さなくても済むよう、描画側が見る版番号を付ける
    e.rev = (e.rev || 0) + 1;
  }

  /** 線路の中の制限速度の区間 [{s0, s1, v}] */
  _limits(e) {
    const out = [];
    const push = (s0, s1, v) => {
      const last = out[out.length - 1];
      if (last && last.v === v) last.s1 = s1;
      else out.push({ s0, s1, v });
    };
    let s = 0;
    for (const g of e.segs) {
      const k = Math.max(Math.abs(g.k0), Math.abs(g.k1));
      const c = e.turnout ? 0 : cantFor(e.kind, k);
      const v = Math.max(15, Math.min(speedLimit(e.kind, k, c), e.speed || Infinity)), end = s + g.L;
      for (const [a, b, w] of e.zones || []) {
        if (b <= s || a >= end) continue;
        if (a > s) push(s, a, v);
        push(Math.max(a, s), Math.min(b, end), Math.min(v, w));
        s = Math.min(b, end);
      }
      if (end > s) push(s, end, v);
      s = end;
    }
    return out;
  }

  removeEdge(e) {
    this.edges.delete(e.id);
    for (const st of [...this.stations.values()]) if (st.edge === e.id) this.stations.delete(st.id);
    this._dropSignals(e.id);
    for (const id of [e.a, e.b]) {
      const n = this.nodes.get(id);
      if (!n) continue;
      if (this.degree(n) === 0) this.nodes.delete(id);
      else for (const s of [1, -1]) if (n.sw[s] === e.id) n.sw[s] = this.at(n, s)[0]?.id;
    }
    this.version++;
    this._st = null;
  }

  /** 線路 id に関わる信号をなくす */
  _dropSignals(id) {
    if (!this.signals.length) return;
    this.signals = this.signals.filter((g) => g.edge !== id && !g.routes.some((r) => r.clear.some((q) => q[0] === id) || r.set.some((q) => q[2] === id)));
    this._sg = null;
  }

  /** 線路を s で切り、間に節点を入れる。端に近ければ既存の節点を返す */
  split(e, s) {
    if (s < 0.5) return this.nodes.get(e.a);
    if (s > e.length - 0.5) return this.nodes.get(e.b);
    const p = e.path.at(s);
    const a = this.nodes.get(e.a), b = this.nodes.get(e.b);
    const n = this.addNode({ x: p.x, y: p.y, z: p.z, th: p.th, g: p.g });
    const [s1, s2] = splitSegs(e.segs, s), [g1, g2] = splitGrades(e.grades, s);
    const opt = { kind: e.kind, turnout: e.turnout, pair: e.pair, speed: e.speed };
    const cut = (a, b) => (Array.isArray(e.structure) ? e.structure.filter(([p, q]) => q > a + 1e-6 && p < b - 1e-6).map(([p, q, ...t]) => [Math.max(p, a) - a, Math.min(q, b) - a, ...t]) : e.structure);
    const part = (l, a, b) => l && l.filter(([p, q]) => q > a + 1e-6 && p < b - 1e-6).map(([p, q, v]) => [Math.max(p, a) - a, Math.min(q, b) - a, v]);
    const dots = (l, a, b) => l && l.filter(([p]) => p >= a && p <= b).map(([p, ...v]) => [p - a, ...v]);
    const cuts = (a, b) => ({ structure: cut(a, b), zones: part(e.zones, a, b), sup: dots(e.sup, a, b), spans: e.spans && e.spans.filter(([p, q]) => q > a && p < b).map(([p, q, l]) => [p - a, q - a, l.map((v) => v - a)]), deck: e.deck && [[0, ...deckAt(e, a)], ...dots(e.deck, a, b), [b - a, ...deckAt(e, b)]] });
    this.edges.delete(e.id);
    this._dropSignals(e.id);
    const e1 = this.addEdge(a, e.aSide, n, -1, s1, { ...opt, ...cuts(0, s), grades: g1 });
    const e2 = this.addEdge(n, 1, b, e.bSide, s2, { ...opt, ...cuts(s, e.length), grades: g2 });
    if (a.sw[e.aSide] === e.id) a.sw[e.aSide] = e1.id;
    if (b.sw[e.bSide] === e.id) b.sw[e.bSide] = e2.id;
    for (const st of this.stations.values()) {
      if (st.edge !== e.id) continue;
      if (st.s < s) st.edge = e1.id;
      else {
        st.edge = e2.id;
        st.s -= s;
      }
    }
    this._st = null;
    this.lastSplit = { from: e.id, s, first: e1.id, second: e2.id };
    this.onSplit?.(this.lastSplit); // 上にいる列車の経路を直すため
    return n;
  }

  /** s のあたりにホームがかかっているか */
  stationAt(e, s, margin = 0) {
    for (const st of this.stationsOn(e)) if (Math.abs(st.s - s) < st.len / 2 + margin) return st;
    return null;
  }

  // ---- 進路 ----

  /** 線路 e を dir（+1: a→b）に進み終えたあとの線路。{edge, dir} または null（行き止まり） */
  next(e, dir) {
    const node = this.nodes.get(dir > 0 ? e.b : e.a);
    const came = dir > 0 ? e.bSide : e.aSide;
    const list = this.at(node, -came);
    if (!list.length) return null;
    let q = list[0];
    if (list.length > 1) q = list.find((x) => x.id === node.sw[-came]) || q;
    // 同じ線路の両端が同じ節点に付くループでも、出る側で向きを決める
    const d = q.a === node.id && q.aSide === -came ? 1 : -1;
    return { edge: q, dir: d, node };
  }

  /** 分岐器の一覧 [{node, side, edges}] */
  turnouts() {
    const out = [];
    for (const n of this.nodes.values()) {
      for (const side of [1, -1]) {
        const l = this.at(n, side);
        if (l.length > 1) out.push({ node: n, side, edges: l });
      }
    }
    return out;
  }

  throwSwitch(node, side) {
    const l = this.at(node, side);
    if (l.length < 2) return null;
    const i = l.findIndex((e) => e.id === node.sw[side]);
    node.sw[side] = l[(i + 1) % l.length].id;
    return node.sw[side];
  }

  /** 行き止まり [{node, side}]（side 側に線路がない） */
  deadEnds() {
    const out = [];
    for (const n of this.nodes.values()) {
      for (const side of [1, -1]) if (!this.at(n, side).length && this.at(n, -side).length) out.push({ node: n, side });
    }
    return out;
  }

  // ---- 検索 ----

  nearestEdge(x, z, max = 12, filter = null) {
    let best = null;
    for (const e of this.edges.values()) {
      if (filter && !filter(e)) continue;
      const b = this.bounds(e);
      if (x < b.x0 - max || x > b.x1 + max || z < b.z0 - max || z > b.z1 + max) continue;
      const r = e.path.nearest(x, z);
      if (r.d <= max && (!best || r.d < best.d)) best = { edge: e, ...r };
    }
    return best;
  }

  nearestNode(x, z, max = 8, filter = null) {
    let best = null;
    for (const n of this.nodes.values()) {
      const d = Math.hypot(n.x - x, n.z - z);
      if (d <= max && (!best || d < best.d) && (!filter || filter(n))) best = { node: n, d };
    }
    return best;
  }

  bounds(e) {
    if (e._b && e._bRev === e.rev) return e._b;
    const b = { x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity };
    for (const p of [...e.path.nodes, e.path.end]) {
      b.x0 = Math.min(b.x0, p.x);
      b.x1 = Math.max(b.x1, p.x);
      b.z0 = Math.min(b.z0, p.z);
      b.z1 = Math.max(b.z1, p.z);
    }
    e._b = b;
    e._bRev = e.rev;
    return b;
  }

  // ---- 線路を引く ----

  /**
   * 端の指定を姿勢に直す。
   *  {node, side}      既存の節点から side 側へ
   *  {edge, s, dir}    既存の線路の途中から dir の向きへ分岐
   *  {x, y, z}         何もない地面
   */
  resolve(end) {
    if (end.node) return { ...this.exitPose(end.node, end.side), free: false, branch: this.at(end.node, end.side).length > 0 };
    if (end.edge) {
      const p = end.edge.path.at(end.s);
      return { x: p.x, y: p.y, z: p.z, th: end.dir > 0 ? p.th : wrap(p.th + Math.PI), g: p.g * end.dir, free: false, branch: true };
    }
    return { x: end.x, y: end.y, z: end.z, th: null, g: null, free: true, branch: false };
  }

  /**
   * from から to へ引く線路の設計。まだ何も変更しない。
   * radius: null = 曲線 1 つで結ぶ / 数値 = その半径で曲げてから直線
   * 返り値: {segs, from, to, length, rMin, grade, limit, errors: [...]} または null
   */
  plan(from, to, { kind = "narrow", radius = null, grade = null } = {}) {
    const K = KINDS[kind];
    const p = this.resolve(from), q = this.resolve(to);
    const turnout = p.branch || q.branch;
    const ease = easeFor(kind);
    let segs;
    if (q.free && p.free) {
      const L = Math.hypot(q.x - p.x, q.z - p.z);
      if (L < 1) return null;
      p.th = Math.atan2(q.z - p.z, q.x - p.x);
      segs = [{ L, k0: 0, k1: 0 }];
    } else if (q.free) {
      const opt = { ease, easeStart: !p.branch };
      segs = radius ? bendThenLine(p, q, radius, opt) : curveTo(p, q, { ...opt, easeEnd: !p.branch });
    } else if (p.free) {
      // 終点側だけ向きが決まっている: 逆から引いて裏返す
      const opt = { ease, easeStart: !q.branch };
      const r = radius ? bendThenLine(q, p, radius, opt) : curveTo(q, p, { ...opt, easeEnd: !q.branch });
      if (r) {
        const e = endPose(q, r);
        p.th = wrap(e.th + Math.PI);
        segs = reverseSegs(r);
      }
    } else {
      const back = { x: q.x, z: q.z, th: wrap(q.th + Math.PI) };
      segs = connect(p, back, { ease, easeStart: !p.branch, easeEnd: !q.branch, radius });
    }
    if (!segs) return { segs: null, from: p, to: q, errors: ["この向きには曲げられません"] };
    const L = totalLength(segs);
    const errors = [];
    const k = maxCurvature(segs);
    const rMin = k > 1e-7 ? 1 / k : Infinity;
    const lim = turnout ? K.rTurnout : K.rMin;
    if (rMin < lim - 0.5) errors.push(`半径が小さすぎます（${Math.round(rMin)} m。最小 ${lim} m）`);
    if (L < 6) errors.push("短すぎます");
    const g0 = p.free ? null : p.g, g1 = q.free ? null : -q.g;
    const grades = gradeProfile(q.y - p.y, L, g0, g1, K.rv);
    const gMax = Math.max(...grades.map((g) => Math.max(Math.abs(g.g0), Math.abs(g.g1))));
    if (gMax > K.gMax + 1e-6) errors.push(`勾配がきつすぎます（${(gMax * 1000).toFixed(0)}‰。最大 ${K.gMax * 1000}‰）`);
    const c = turnout ? 0 : cantFor(kind, k);
    return { segs, grades, from: p, to: q, length: L, rMin, grade: (q.y - p.y) / L, gMax, limit: speedLimit(kind, k, c), cant: c, turnout, errors, kind };
  }

  /** plan の結果どおりに線路を張る。返り値は {edge, end}（end は続きを引くための端） */
  build(from, to, plan, opt = {}) {
    if (!plan || !plan.segs || plan.errors.length) return null;
    const fix = (end, pose, other) => {
      if (end.node) return { node: end.node, side: end.side };
      if (end.edge) {
        let { edge, s } = end;
        // 同じ線路を先に切った場合は、切ったあとの線路に読み替える
        if (!this.edges.has(edge.id)) {
          const l = this.lastSplit;
          if (!l || l.from !== edge.id) return null;
          if (s >= l.s) {
            edge = this.edges.get(l.second);
            s -= l.s;
          } else edge = this.edges.get(l.first);
        }
        const nearA = s < 0.5, nearB = s > edge.length - 0.5;
        const n = this.split(edge, s);
        // 端の節点に寄せたときは、線路の向きと節点の向きの対応を直す
        const same = nearA ? edge.aSide : nearB ? -edge.bSide : 1;
        return { node: n, side: end.dir * same };
      }
      const n = this.addNode({ x: pose.x, y: pose.y, z: pose.z, th: pose.th, g: other });
      return { node: n, side: 1 };
    };
    const gs = plan.grades;
    const a = fix(from, plan.from, gs[0].g0);
    if (!a) return null;
    let b;
    if (plan.to.free) {
      const e = endPose(plan.from, plan.segs);
      const n = this.addNode({ x: plan.to.x, y: plan.to.y, z: plan.to.z, th: e.th, g: gs[gs.length - 1].g1 });
      b = { node: n, side: -1 };
    } else b = fix(to, plan.to, 0);
    if (!b) return null;
    const edge = this.addEdge(a.node, a.side, b.node, b.side, plan.segs, { kind: plan.kind, turnout: plan.turnout, ...opt });
    return { edge, end: { node: b.node, side: -b.side }, start: { node: a.node, side: -a.side } };
  }

  /** e の右（side = +1）または左（-1）に平行な線路を張る。端が既存の節点に重なれば、そこにつなぐ */
  parallel(e, side, spacing = KINDS[e.kind].spacing) {
    const off = side * spacing;
    const segs = offsetSegs(e.segs, off);
    if (segs.some((g) => !g || g.L <= 0)) return null;
    const pose = (s, back) => {
      const p = e.path.at(s);
      return { x: p.x - Math.sin(p.th) * off, y: p.y, z: p.z + Math.cos(p.th) * off, th: p.th, g: p.g };
    };
    const end = (p, need) => {
      for (const n of this.nodes.values()) {
        if (Math.hypot(n.x - p.x, n.z - p.z) > 0.4 || Math.abs(n.y - p.y) > 0.2) continue;
        const same = Math.cos(n.th - p.th) > 0.999, opp = Math.cos(n.th - p.th) < -0.999;
        if (!same && !opp) continue;
        const side = same ? need : -need;
        if (!this.at(n, side).length) return { node: n, side };
      }
      return { node: this.addNode(p), side: need };
    };
    const a = end(pose(0), 1), b = end(pose(e.length), -1);
    const L = totalLength(segs), f = L / e.length;
    const grades = e.grades.map((g) => ({ L: g.L * f, g0: g.g0 / f, g1: g.g1 / f }));
    e.pair = side;
    e.rev++;
    return this.addEdge(a.node, a.side, b.node, b.side, segs, { kind: e.kind, grades, pair: -side, turnout: e.turnout, structure: Array.isArray(e.structure) ? e.structure.map(([p, q, ...t]) => [p * f, q * f, ...t]) : e.structure, speed: e.speed });
  }

  // ---- 駅 ----

  addStation(e, s, { name, len = 60, side = 1 } = {}) {
    len = Math.min(len, e.length - 2);
    if (len < 15) return null;
    s = Math.max(len / 2 + 0.5, Math.min(e.length - len / 2 - 0.5, s));
    const st = { id: this._id("s"), edge: e.id, s, len, side, name: name || `駅 ${this.stations.size + 1}` };
    this.stations.set(st.id, st);
    this._st = null;
    this.version++;
    return st;
  }

  // ---- 保存 ----

  toJSON() {
    const r = (v, d = 6) => Number(v.toFixed(d));
    return {
      v: 1, seq: this.seq,
      nodes: [...this.nodes.values()].map((n) => [n.id, r(n.x, 5), r(n.y, 5), r(n.z, 5), r(n.th, 10), r(n.g, 9), n.sw]),
      edges: [...this.edges.values()].map((e) => ({
        id: e.id, a: e.a, b: e.b, as: e.aSide, bs: e.bSide, kind: e.kind, turnout: e.turnout || undefined, pair: e.pair || undefined,
        structure: e.structure === "auto" ? undefined : e.structure, speed: e.speed || undefined, zones: e.zones || undefined, deck: e.deck || undefined, sup: e.sup || undefined, spans: e.spans || undefined,
        segs: e.segs.map((g) => [r(g.L), r(g.k0, 12), r(g.k1, 12)]), grades: e.grades.map((g) => [r(g.L), r(g.g0, 9), r(g.g1, 9)]),
      })),
      stations: [...this.stations.values()],
      signals: this.signals.length ? this.signals : undefined,
    };
  }

  static fromJSON(d) {
    if (!d || d.v !== 1 || !Array.isArray(d.nodes) || !Array.isArray(d.edges)) throw new Error("路線データの形式が違います");
    const net = new Network();
    for (const [id, x, y, z, th, g, sw] of d.nodes) {
      if (![x, y, z, th, g].every(Number.isFinite)) throw new Error("路線データの数値が壊れています");
      net.nodes.set(id, { id, x, y, z, th, g, sw: { ...sw } });
    }
    for (const e of d.edges) {
      const a = net.nodes.get(e.a), b = net.nodes.get(e.b);
      if (!a || !b || !KINDS[e.kind]) throw new Error("路線データに足りない節点があります");
      const segs = e.segs.map(([L, k0, k1]) => ({ L, k0, k1 })), grades = e.grades.map(([L, g0, g1]) => ({ L, g0, g1 }));
      if (![...segs.flatMap(Object.values), ...grades.flatMap(Object.values)].every(Number.isFinite)) throw new Error("路線データの数値が壊れています");
      net.addEdge(a, e.as, b, e.bs, segs, { id: e.id, kind: e.kind, turnout: e.turnout, pair: e.pair, structure: e.structure, speed: e.speed, zones: e.zones, deck: e.deck, sup: e.sup, spans: e.spans, grades });
    }
    for (const [id, , , , , , sw] of d.nodes) net.nodes.get(id).sw = { ...sw };
    for (const s of d.stations || []) if (net.edges.has(s.edge)) net.stations.set(s.id, { ...s });
    net.signals = (d.signals || []).filter((g) => net.edges.has(g.edge) && g.routes.every((r) => r.clear.every((q) => net.edges.has(q[0])) && r.set.every((q) => net.nodes.has(q[0]) && net.edges.has(q[2]))));
    net._st = net._sg = null;
    net.seq = d.seq || 1 + Math.max(0, ...[...net.nodes.keys(), ...net.edges.keys()].map((k) => parseInt(k.slice(1), 10) || 0));
    return net;
  }
}

export { bend };
