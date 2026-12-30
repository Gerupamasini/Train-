// 列車の走行（描画に依存しない）
//
// Route: 列車がまたがっている線路の並び。u は列車ごとの通算距離で、編成の +x 側（先頭車側）が大きい。
// Train: 運転台の操作 → 引張力・ブレーキ力・走行抵抗・勾配 → 加速度 → 位置。
import { G, clamp } from "./curve.js";
import { cantFor } from "./network.js";

const KGF = 9.80665; // N

export class Route {
  constructor(net, edge, s, dir) {
    this.net = net;
    // 位置 s を u = 0 とする
    this.items = [{ edge, dir, u0: dir > 0 ? -s : s - edge.length, u1: dir > 0 ? edge.length - s : s }];
  }

  get lo() {
    return this.items[0].u0;
  }

  get hi() {
    return this.items[this.items.length - 1].u1;
  }

  /** hi 側（または lo 側）へ、u を含むまで延ばす。行き止まりなら false */
  reach(u) {
    while (u > this.hi) {
      const t = this.items[this.items.length - 1];
      const n = this.net.next(t.edge, t.dir);
      if (!n) return false;
      this.items.push({ edge: n.edge, dir: n.dir, u0: t.u1, u1: t.u1 + n.edge.length });
    }
    while (u < this.lo) {
      const t = this.items[0];
      const n = this.net.next(t.edge, -t.dir);
      if (!n) return false;
      this.items.unshift({ edge: n.edge, dir: -n.dir, u0: t.u0 - n.edge.length, u1: t.u0 });
    }
    return true;
  }

  /** 列車が離れた線路を手放す */
  trim(a, b) {
    while (this.items.length > 1 && this.items[0].u1 < a - 1) this.items.shift();
    while (this.items.length > 1 && this.items[this.items.length - 1].u0 > b + 1) this.items.pop();
  }

  locate(u) {
    let i = this.items.length - 1;
    while (i > 0 && this.items[i].u0 > u) i--;
    const t = this.items[i];
    const w = clamp(u, t.u0, t.u1);
    return { edge: t.edge, dir: t.dir, s: t.dir > 0 ? w - t.u0 : t.u1 - w, over: u - w };
  }

  /** u の位置と姿勢。th / g / k / c は +u へ向かう向きで表す。線路の端を越えた分は接線方向に延ばす */
  frame(u, out = {}) {
    const l = this.locate(u);
    l.edge.path.at(l.s, out);
    if (l.dir < 0) {
      out.th += Math.PI;
      out.g = -out.g;
      out.k = -out.k;
      out.c = -out.c;
    }
    if (l.over) {
      out.x += Math.cos(out.th) * l.over;
      out.z += Math.sin(out.th) * l.over;
      out.y += out.g * l.over;
    }
    out.edge = l.edge;
    return out;
  }

  /** 線路 from が 2 本に切られたとき、中身を差し替える */
  replace({ from, s, first, second }) {
    const a = this.net.edges.get(first), b = this.net.edges.get(second);
    this.items = this.items.flatMap((t) => {
      if (t.edge.id !== from) return [t];
      return t.dir > 0
        ? [{ edge: a, dir: 1, u0: t.u0, u1: t.u0 + s }, { edge: b, dir: 1, u0: t.u0 + s, u1: t.u1 }]
        : [{ edge: b, dir: -1, u0: t.u0, u1: t.u1 - s }, { edge: a, dir: -1, u0: t.u1 - s, u1: t.u1 }];
    });
  }
}

let seq = 1;

export class Train {
  constructor(net, def, { id, model, variant, units, edge, s, dir = 1, shuttle = false, service = "", pass = [] }) {
    Object.assign(this, { net, def, model, variant, units });
    this.id = id || `t${seq++}`;
    this._form(units);
    this.route = new Route(net, edge, s, dir);
    this.u = 0; // 編成の中心
    this.v = 0; // m/s（0 以上）
    this.cab = 1; // 運転している側（+1 = +x 側の先頭）
    this.reverser = 1;
    this.power = 0;
    this.brake = def.brakeNotches; // 0 = ゆるめ、brakeNotches + 1 = 非常
    this.demand = null; // 自動運転の連続的な指令（-1〜1）
    this.auto = false;
    this.shuttle = shuttle; // 自動運転のとき、行き止まりで折り返す
    this.service = service; // 列車の名前
    this.pass = pass; // 停まらない駅の名前
    this.signals = null; // 信号（signals.js）。world.js が入れる
    this.guard = true; // 保安装置
    this.guardBrake = false;
    this.effP = 0; // 応答遅れを含む力行・ブレーキ
    this.effB = 1;
    this.a = 0;
    this.force = 0;
    this.odo = 0; // 走った距離（車輪の回転と音に使う）
    this.doors = 0;
    this.dwell = 0;
    this.idle = 0;
    this.skip = null; // 停車を終えた駅
    this.next = null;
    this.events = [];
    this._f = {};
  }

  _form(units) {
    const c = this.def.consist(units);
    this.units = units;
    this.length = c.length;
    this.cars = c.cars;
    this.mass = this.def.mass * units * 1000;
  }

  /**
   * 両数を units に替えたときの編成の中心 u。free(u, half) は、そこがほかの列車と重ならないか。置けなければ null。
   * 駅の近くでは停止位置までの残りの距離を、それ以外では先頭の位置を変えない。後ろがつかえるときは、中央か後端を変えない
   */
  placeFor(units, free = () => true) {
    const d = this.heading, half = this.def.consist(units).length / 2;
    const s = this.scan(400).stations[0];
    const fit = (h) => Math.min(h, s.st.len / 2); // scan の停止位置と同じ決め方
    const grow = half - this.half;
    const shifts = [-grow, 0, grow]; // 中心の、進む向きへの移動
    if (s && s.d < 400) shifts.unshift(fit(half) - fit(this.half) - grow);
    const u = shifts.map((x) => this.u + d * x).find((q) => this.route.reach(q + half) && this.route.reach(q - half) && free(q, half));
    this.route.trim(this.u - this.half, this.u + this.half);
    return u ?? null;
  }

  /** 両数を替える。u は placeFor の値。速度や運転の状態はそのまま */
  setUnits(units, u) {
    this._form(units);
    this.u = u;
    this.route.reach(u + this.half);
    this.route.reach(u - this.half);
    this.route.trim(u - this.half, u + this.half);
  }

  get half() {
    return this.length / 2;
  }

  /** 進む向き（u の増減） */
  get heading() {
    return this.cab * this.reverser;
  }

  get kmh() {
    return this.v * 3.6;
  }

  get EB() {
    return this.def.brakeNotches + 1;
  }

  /** 進む向きの先端の u */
  lead(d = this.heading) {
    return this.u + d * this.half;
  }

  /** 置けるか（両端が線路に収まるか） */
  fitsTrack() {
    return this.route.reach(this.u + this.half) && this.route.reach(this.u - this.half);
  }

  // ---- 操作 ----

  setPower(n) {
    this.power = clamp(n, 0, this.def.powerNotches);
    if (this.power) this.brake = 0;
  }

  setBrake(n) {
    this.brake = clamp(n, 0, this.EB);
    if (this.brake) this.power = 0;
  }

  /** ワンハンドルの 1 段分: +1 力行側、-1 ブレーキ側 */
  step1(d) {
    if (d > 0) {
      if (this.brake) this.setBrake(this.brake - 1);
      else this.setPower(this.power + 1);
    } else if (this.power) this.setPower(this.power - 1);
    else this.setBrake(this.brake + 1);
  }

  /** 自動運転の入・切。停車中に切り替えても、停車時間が残らないようにする */
  setAuto(on) {
    this.auto = on;
    this.demand = null;
    this.power = 0;
    this.brake = on ? 0 : 4;
    this.dwell = on && this.doors ? 3 : 0;
  }

  turnBack() {
    if (this.v > 0) return false;
    this.cab = -this.cab;
    this.reverser = 1;
    this.skip = null;
    return true;
  }

  // ---- 前方の見通し ----

  /** 進む先を dist (m) まで調べる: 制限速度の区間、駅、行き止まり、前の列車 */
  scan(dist, others = []) {
    const d = this.heading;
    const u = this.lead(d);
    const l = this.route.locate(u);
    let edge = l.edge, dir = l.dir * d, s = l.s, at = 0;
    const out = { limits: [], stations: [], end: null, train: null, hold: null };
    const seen = new Set(); // 出発した線路は、ひと回りして戻ったときにもう一度だけ調べる
    // 編成の下の制限（後ろが抜けるまで守る）
    let now = 999;
    for (const t of this.route.items) {
      const a = Math.max(t.u0, this.u - this.half), b = Math.min(t.u1, this.u + this.half);
      if (a >= b) continue;
      const s0 = t.dir > 0 ? a - t.u0 : t.u1 - b, s1 = s0 + (b - a);
      for (const q of t.edge.limits) if (q.s1 > s0 && q.s0 < s1) now = Math.min(now, q.v);
    }
    out.now = Math.min(now, this.def.maxSpeed);
    for (let i = 0; i < 400 && at < dist; i++) {
      const left = dir > 0 ? edge.length - s : s;
      for (const q of dir > 0 ? edge.limits : [...edge.limits].reverse()) {
        const a = dir > 0 ? q.s0 - s : s - q.s1;
        const b = dir > 0 ? q.s1 - s : s - q.s0;
        if (b > 0) out.limits.push({ d: at + Math.max(0, a), v: Math.min(q.v, this.def.maxSpeed) });
      }
      for (const st of this.net.stationsOn(edge)) {
        // 停止位置: ホームの中央に編成の中央を合わせる（はみ出すときは先頭をホームの端に）
        const fit = this.length <= st.len ? this.half : st.len / 2;
        const p = (st.s - s) * dir + fit;
        if (p > -6) out.stations.push({ st, d: at + p, visit: `${st.id}:${dir}`, pass: !this.stopsAt(st.name) });
      }
      for (const o of others) {
        if (o === this) continue;
        for (const [a, b] of o.occupied(edge)) {
          const p = dir > 0 ? a - s : s - b;
          const q = dir > 0 ? b - s : s - a;
          if (q > 0 && !(out.train && out.train.d <= at + p)) out.train = { train: o, d: at + Math.max(p, 0) };
        }
      }
      if (this.signals && others.length) { // 表示のために先を見るだけのとき（others なし）は、進路を開かない
        const l = this.net.signalsOn(edge);
        if (l.length) {
          const held = l.filter((g) => g.dir === dir && (g.s - s) * dir > 0).sort((a, b) => (a.s - b.s) * dir)
            .find((g) => !(out.train && out.train.d < at + (g.s - s) * dir) && !this.signals.ask(this.net, others, this, g));
          if (held) {
            const p = at + (held.s - s) * dir;
            if (out.train && out.train.d > p) out.train = null;
            out.hold = { d: p, signal: held };
          }
        }
      }
      if (out.train || out.hold) break;
      at += left;
      const n = this.net.next(edge, dir);
      if (!n) {
        out.end = { d: at };
        break;
      }
      edge = n.edge;
      dir = n.dir;
      s = dir > 0 ? 0 : edge.length;
      const key = `${edge.id}:${dir}`;
      if (seen.has(key)) break; // ひと回りした
      seen.add(key);
    }
    out.stations.sort((a, b) => a.d - b.d);
    return out;
  }

  /** この列車がいる範囲 [[線路の id, s0, s1], ...] */
  spans() {
    const a = this.u - this.half, b = this.u + this.half, out = [];
    for (const t of this.route.items) {
      const p = Math.max(t.u0, a), q = Math.min(t.u1, b);
      if (p < q) out.push(t.dir > 0 ? [t.edge.id, p - t.u0, q - t.u0] : [t.edge.id, t.u1 - q, t.u1 - p]);
    }
    return out;
  }

  /** 駅 name に停まる列車か */
  stopsAt(name) {
    return !this.pass.includes(name);
  }

  /** 線路 e のうち、この列車がいる範囲 [[s0, s1]]。u・half を渡すと、そこにいるとした範囲 */
  occupied(e, u = this.u, half = this.half) {
    const out = [];
    for (const t of this.route.items) {
      if (t.edge !== e) continue;
      const a = Math.max(t.u0, u - half), b = Math.min(t.u1, u + half);
      if (a >= b) continue;
      out.push(t.dir > 0 ? [a - t.u0, b - t.u0] : [t.u1 - b, t.u1 - a]);
    }
    return out;
  }

  // ---- 力 ----

  /** 力行ノッチ p（0〜1）での引張力 (N) */
  traction(p, v) {
    if (p <= 0) return 0;
    const d = this.def, kmh = v * 3.6;
    const F0 = this.mass * 1.07 * d.startAccel + this.resistance(0);
    let P = d.power * this.units * 1000;
    if (d.gears) P *= d.gears.find((g) => kmh < g.to).eff;
    // 高い速度では、公表の最高速度を大きく超えないように弱める
    const cut = clamp((d.maxSpeed + 5 - kmh) / 5, 0, 1);
    return Math.min(F0 * Math.min(1, 0.25 + 0.95 * p), (P * p) / Math.max(v, 0.5)) * cut;
  }

  resistance(v) {
    const d = this.def, V = v * 3.6, W = this.mass / 1000;
    const [a, b, c] = d.resist;
    const air = d.aero ? d.aero * this.units : c + d.resistPerCar * (this.units - 1);
    return (W * (a + b * V) + air * V * V) * KGF;
  }

  /** 勾配と曲線による力 (N)。+u の向きが正 */
  slope(d) {
    let f = 0;
    for (const c of this.cars) {
      const q = this.route.frame(this.u + c.c, this._f);
      f -= (this.mass / this.cars.length) * G * q.g;
      // 曲線抵抗: 狭軌 600/R、標準軌 800/R (kgf/t)
      const r = (this.def.gauge === "narrow" ? 600 : 800) * Math.abs(q.k);
      this._curve += (this.mass / this.cars.length / 1000) * r * KGF;
    }
    return f * d;
  }

  // ---- 1 ステップ ----

  step(dt, others = []) {
    if (this.dwell > 0 || this.doors) {
      this.power = 0;
      this.brake = Math.max(this.brake, 4);
    }
    const d = this.heading, def = this.def;
    this.view = this.scan(this._sight(), others);
    this._patterns(this.view);
    if (this.auto) this._drive(dt);
    else this.demand = null;

    // 指令
    let p = this.power / def.powerNotches, b = this.brake / def.brakeNotches;
    if (this.demand !== null) {
      p = Math.max(0, this.demand);
      b = Math.max(0, -this.demand);
    }
    let eb = this.brake >= this.EB;
    this.guardBrake = false;
    const hold = this.stopAt < 0.4; // 止まる位置まで来たら力行させない
    if (this.guard && !this.auto && (hold || this.v > this.vGuard + Math.min(0.6, this.vGuard * 0.2))) {
      this.guardBrake = true;
      p = 0;
      b = 1;
      if (this.v > this.vGuard + 4) eb = true;
    }
    this.effP += (p - this.effP) * Math.min(1, dt / 0.5);
    this.effB += ((eb ? 1.3 : b) - this.effB) * Math.min(1, dt / def.brakeLag);
    if (this.effB < 0.004) this.effB = 0;
    const kmh = this.v * 3.6;
    const Fb = this.mass * 1.07 * (eb && this.effB > 1 ? def.emergency(kmh) : def.brake(kmh) * Math.min(1, this.effB));
    const Ft = this.effB > 0.05 ? 0 : this.traction(this.effP, this.v);
    this._curve = 0;
    const Fg = this.slope(d);
    const R = this.resistance(this.v) + this._curve;
    const M = this.mass * 1.07;
    this.force = Ft;
    this.brakeForce = Fb;
    let a;
    if (this.v < 0.01) {
      const push = Ft + Fg;
      // 止まっているとき: ブレーキと静止抵抗が勝てば動かない。後ろへは転がさない
      a = push > Fb + R ? (push - Fb - R) / M : 0;
      if (a === 0) this.v = 0;
    } else a = (Ft + Fg - Fb - R) / M;
    let v = this.v + a * dt;
    if (v < 0) v = 0;
    this.a = (v - this.v) / dt;
    this.v = v;
    this._move(v * d * dt);
    if (this.dwell > 0) {
      this.dwell -= dt;
      if (this.dwell <= 0) this._depart();
    }
  }

  _move(du) {
    if (!du) return;
    const d = Math.sign(du);
    if (!this.route.reach(this.u + du + d * this.half)) {
      // 行き止まり
      const lim = d > 0 ? this.route.hi : this.route.lo;
      if ((this.u + du + d * this.half - lim) * d > 0) {
        if (this.v > 0.3) this.events.push({ type: "bump", v: this.v * 3.6 });
        this.u = lim - d * this.half;
        this.v = 0;
        this.setBrake(this.EB);
        return;
      }
    }
    this.u += du;
    this.odo += du;
    this.route.trim(this.u - this.half, this.u + this.half);
  }

  _sight() {
    const b = this.def.brake(this.kmh) * 0.6;
    return clamp((this.v * this.v) / (2 * b) + 400, 600, 9000);
  }

  /** 止まる位置までの距離 x (m) から、いま許される速度 (m/s)。高速では減速度が低いので数値で積む */
  _allow(x, v1, k) {
    let v = v1;
    if (x <= 0) return v1;
    const n = 24, h = x / n;
    for (let i = 0; i < n; i++) v = Math.sqrt(v * v + 2 * this.def.brake(v * 3.6) * k * h);
    return v;
  }

  _patterns(q) {
    const auto = (x, v) => this._allow(x, v, 0.62), guard = (x, v) => this._allow(x, v, 0.86);
    let va = q.now / 3.6, vg = q.now / 3.6 + 0.8;
    this.nextLimit = null;
    for (const l of q.limits) {
      const v = l.v / 3.6;
      va = Math.min(va, auto(l.d - 5, v));
      vg = Math.min(vg, guard(l.d, v) + 0.8);
      if (l.v < q.now && !this.nextLimit) this.nextLimit = l;
    }
    const stop = Math.min(q.end ? q.end.d - 4 : Infinity, q.train ? q.train.d - 25 : Infinity, q.hold ? q.hold.d - 8 : Infinity);
    this.stopAt = stop;
    if (stop < Infinity) {
      va = Math.min(va, auto(stop, 0));
      vg = Math.min(vg, stop > 0.4 ? guard(stop - 0.4, 0) : 0);
    }
    this.vAuto = Math.min(va, q.now / 3.6 - 0.4);
    this.slowing = va < q.now / 3.6 - 0.45; // 減速の曲線に乗っているか
    this.vGuard = vg;
    this.limitNow = q.now;
    this.next = q.stations.find((s) => s.visit !== this.skip && !s.pass) || null;
    // 停車を終えた駅を離れたら、次に来たときは止まる
    if (this.skip && !q.stations.some((s) => s.visit === this.skip && s.d < 5)) this.skip = null;
  }

  // ---- 自動運転 ----

  _drive(dt) {
    if (this.dwell > 0) {
      this.demand = -0.6;
      return;
    }
    let vt = this.vAuto, need = 0;
    const aim = (x, k) => {
      // 残り x で止まるのに必要な減速度（ブレーキの割合）
      const b = (this.v * this.v) / (2 * Math.max(x, 0.05));
      need = Math.max(need, b / this.def.brake(this.kmh * 0.7));
      vt = Math.min(vt, this._allow(x, 0, k));
    };
    let target = null;
    if (this.next && this.next.d < 9000) {
      aim(this.next.d, 0.6);
      target = this.next.d;
    }
    if (this.stopAt < (target ?? Infinity)) {
      aim(this.stopAt, 0.6);
      target = this.stopAt;
    }
    const e = vt - this.v;
    if (target !== null && this.v < 0.12 && target < 1.2) {
      this.v = 0;
      this.demand = -0.7;
      if (this.next && target === this.next.d) this._arrive();
      else if (this.shuttle && this.view.end && !this.view.train && !this.view.hold && (this.idle += dt) > 15) {
        this.idle = 0;
        this.turnBack();
      }
      return;
    }
    if (target !== null && target < 30 && this.v < 3) {
      // 最後の数 m: 目標の速度に沿わせる
      const vs = Math.sqrt(2 * 0.35 * Math.max(target, 0));
      const g = vs - this.v;
      this.demand = g > 0.12 ? clamp(g * 0.6, 0.1, 0.4) : clamp((this.v * this.v) / (2 * Math.max(target, 0.05)) / this.def.brake(0), 0.05, 1) * -1;
      return;
    }
    // 減速の曲線に沿うときは、曲線どおりの減速度を先に効かせ、ずれの分だけ足し引きする
    const onCurve = this.slowing || (target !== null && vt < this.vAuto - 0.01);
    if (onCurve && e < 0.25) this.demand = -clamp(0.6 - e * 0.7, 0, 1);
    else if (e < 0) this.demand = -clamp(Math.max(need > 0.35 ? need : 0, -e * 0.45), 0.05, 1);
    else if (this._coast && e < 1.4) this.demand = 0;
    else {
      this._coast = e < 0.35;
      this.demand = clamp(e * 0.5, 0, 1);
    }
  }

  _arrive() {
    const s = this.next;
    this.events.push({ type: "arrive", station: s.st, error: s.d });
    this.doors = this.cab * this.reverser;
    this.skip = s.visit;
    this.turning = Boolean(this.shuttle && s.visit === `${s.st.id}:${s.st.turn}`); // 終点（turn の向きに着いた列車）: 扉を閉めたら折り返す
    this.dwell = this.turning ? 60 : 20;
  }

  /** 駅 st に、線路の dir の向きを前にして止まっている状態にする。位置（route と u）は先に決めておく */
  arriveAt(st, dir) {
    const stop = this.stopsAt(st.name);
    Object.assign(this, { v: 0, a: 0, effP: 0, effB: 1, demand: null, force: 0, guardBrake: false, view: null, next: null, reverser: 1, idle: 0 });
    this.cab = this.route.locate(this.u).dir * dir;
    this.power = 0;
    this.brake = this.auto ? 0 : 4;
    this.skip = `${st.id}:${dir}`;
    this.turning = Boolean(this.shuttle && this.skip === `${st.id}:${st.turn}`);
    this.dwell = this.auto ? 15 : 0;
    this.doors = stop ? this.heading : 0;
    this.events.length = 0;
  }

  _depart() {
    this.dwell = 0;
    this.doors = 0;
    this.events.push({ type: "depart" });
    if (this.turning && this.v === 0) {
      const st = this.skip?.split(":");
      this.turnBack();
      if (st) this.skip = `${st[0]}:${-st[1]}`;
    }
    this.turning = false;
  }

  /** 手動運転で扉を開け閉めする。駅の停止位置の近くでだけ開く */
  toggleDoors() {
    if (this.v > 0) return null;
    if (this.doors) {
      this.doors = 0;
      this.dwell = 0;
      this.events.push({ type: "depart" });
      return true;
    }
    const s = (this.view?.stations || []).find((q) => Math.abs(q.d) < 15);
    if (!s) return false;
    this.doors = 1;
    this.skip = s.visit;
    this.events.push({ type: "arrive", station: s.st, error: s.d });
    return true;
  }

  // ---- 表示用 ----

  /** 機関の回転数（気動車） */
  get rpm() {
    const g = this.def.gears?.find((q) => this.kmh < q.to);
    if (!g) return 0;
    if (this.effP < 0.05) return 650;
    return g.rpm ? clamp(g.rpm * this.kmh, 900, 2100) : 1250 + 750 * this.effP;
  }

  get gear() {
    return this.def.gears?.find((q) => this.kmh < q.to)?.name || null;
  }

  toJSON() {
    const l = this.route.locate(this.u);
    return { model: this.model, variant: this.variant, units: this.units, edge: l.edge.id, s: Number(l.s.toFixed(3)), dir: l.dir, cab: this.cab, auto: this.auto, ...(this.shuttle && { shuttle: true }), ...(this.service && { service: this.service }), ...(this.pass.length && { pass: this.pass }) };
  }
}

export { cantFor };
