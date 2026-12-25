// 線路を引く・駅を置く・列車を置く・撤去する
import * as THREE from "three";
import { Path, clamp } from "./curve.js";
import { KINDS, Network, cantFor } from "./network.js";
import { frameAt } from "./kit.js";

const SNAP = 14; // 画面上の吸い付きの距離 (px)

export class Editor {
  /** hooks: {message(text, kind), label(html, x, y), changed(), select(train)} */
  constructor(world, cameras, el, hooks) {
    Object.assign(this, { world, cameras, el, hooks });
    this.tool = "track";
    this.opt = { kind: "narrow", lift: 1, radius: null, double: false, station: { name: "", len: 60, side: 1 }, train: { model: "kiha101", variant: null, units: 2 } };
    this.on = false;
    this.from = null;
    this.hover = null;
    this.undoList = [];
    this.redoList = [];
    this.root = new THREE.Group();
    this.root.visible = false;
    world.scene.add(this.root);
    const mat = (color, opacity = 0.75) => new THREE.MeshBasicMaterial({ color, transparent: true, opacity, depthTest: false, depthWrite: false, side: THREE.DoubleSide, fog: false, toneMapped: false });
    this.mats = { ok: mat(0x3fb47f), bad: mat(0xe5484d), hi: mat(0xffc53d, 0.6), node: mat(0xffffff, 0.95), sw: mat(0x4aa8ff, 0.95), off: mat(0xffffff, 0.35) };
    this.ribbon = new THREE.Mesh(new THREE.BufferGeometry(), this.mats.ok);
    this.ribbon.frustumCulled = false;
    this.ribbon.renderOrder = 20;
    this.marker = new THREE.Mesh(new THREE.RingGeometry(0.72, 1, 40).rotateX(-Math.PI / 2), this.mats.node);
    this.marker.renderOrder = 21;
    this.root.add(this.ribbon, this.marker);
    this.dots = new THREE.Group();
    this.root.add(this.dots);
    this.ball = new THREE.CircleGeometry(1, 24).rotateX(-Math.PI / 2);
    this.ray = new THREE.Raycaster();
    this.mouse = null;
    el.addEventListener("pointermove", (e) => {
      if (!this.on) return;
      this.mouse = [e.clientX, e.clientY];
      if (e.pointerType !== "touch") this.refresh();
    });
    el.addEventListener("pointerdown", (e) => (this.down = [e.clientX, e.clientY, e.button, e.isPrimary]));
    el.addEventListener("pointerup", (e) => {
      const d = this.down;
      this.down = null;
      if (!this.on || !d || !d[3] || Math.hypot(e.clientX - d[0], e.clientY - d[1]) > 6) return;
      this.mouse = [e.clientX, e.clientY];
      if (d[2] === 2) return this.cancel();
      if (d[2] === 0) this.click();
    });
    el.addEventListener("contextmenu", (e) => this.on && e.preventDefault());
    el.addEventListener("pointerleave", () => this.hooks.label(null));
  }

  enable(on) {
    this.on = on;
    this.root.visible = on;
    this.cancel();
    if (on) this.dotsUpdate();
  }

  setTool(t) {
    this.tool = t;
    this.cancel();
    this.dotsUpdate();
  }

  cancel() {
    this.from = null;
    this.hover = null;
    this._ribbon(null);
    this.marker.visible = false;
    this.hooks.label(null);
    if (this.mouse && this.on) this.refresh();
  }

  // ---- 位置を調べる ----

  _ground() {
    const r = this.el.getBoundingClientRect();
    const v = new THREE.Vector2(((this.mouse[0] - r.left) / r.width) * 2 - 1, -((this.mouse[1] - r.top) / r.height) * 2 + 1);
    this.world.camera.updateMatrixWorld();
    this.ray.setFromCamera(v, this.world.camera);
    const { origin: o, direction: d } = this.ray.ray;
    return this.world.ground.raycast(o.x, o.y, o.z, d.x, d.y, d.z);
  }

  _screen(x, y, z) {
    const r = this.el.getBoundingClientRect(), v = new THREE.Vector3(x, y, z).project(this.world.camera);
    if (v.z > 1 || v.z < -1) return [1e9, 1e9];
    return [r.left + ((v.x + 1) / 2) * r.width, r.top + ((1 - v.y) / 2) * r.height];
  }

  _near(x, y, z) {
    const [a, b] = this._screen(x, y, z);
    return Math.hypot(a - this.mouse[0], b - this.mouse[1]);
  }

  /** マウスの下の線路。高架の上もつかめるよう、線路の高さの面でも探す */
  _edge(filter = null, px = SNAP) {
    const { net } = this.world;
    const { origin: o, direction: d } = this.ray.ray;
    let best = null;
    const g = this._ground();
    if (!g) return null;
    const hs = new Set([Math.round(g.y)]);
    for (const e of net.edges.values()) hs.add(Math.round(e.path.at(e.length / 2).y));
    for (const h of [...hs].slice(0, 24)) {
      const t = d.y < -1e-4 ? (h - o.y) / d.y : -1;
      if (t <= 0 || t > 6000) continue;
      const x = o.x + d.x * t, z = o.z + d.z * t;
      const r = net.nearestEdge(x, z, 40, filter);
      if (!r) continue;
      const p = r.edge.path.at(r.s), q = this._near(p.x, p.y, p.z);
      if (q <= px && (!best || q < best.px)) best = { ...r, px: q, at: { ...p } };
    }
    return best;
  }

  _same(kind) {
    const n = this.opt.kind === "narrow";
    return (kind === "narrow") === n;
  }

  /** 線路の端として使えるもの: 行き止まり → 線路の途中 → 地面 */
  _end() {
    const { net } = this.world;
    let best = null;
    for (const q of net.deadEnds()) {
      const e = net.at(q.node, -q.side)[0];
      if (!this._same(e.kind)) continue;
      // 引き始めた端のすぐ近く（複線の相手の端など）には吸い付かない
      const f = this.from && (this.from.node || (this.from.edge ? this.from.edge.path.at(this.from.s, {}) : this.from));
      if (f && Math.hypot(f.x - q.node.x, f.z - q.node.z) < 12) continue;
      const d = this._near(q.node.x, q.node.y, q.node.z);
      if (d < SNAP * 1.3 && (!best || d < best.d)) best = { d, end: { node: q.node, side: q.side }, p: q.node, kind: "end" };
    }
    if (best) return best;
    const g = this._ground();
    const r = this._edge((e) => this._same(e.kind));
    if (r) return { end: { edge: r.edge, s: r.s, dir: 1 }, p: r.at, kind: "mid" };
    if (!g) return null;
    return { end: { x: g.x, y: g.y + this.opt.lift, z: g.z }, p: { x: g.x, y: g.y, z: g.z }, kind: "free" };
  }

  // ---- 表示 ----

  _ribbon(plans, w = 1.6) {
    const pos = [], idx = [];
    for (const q of plans || []) {
      const path = q.path || new Path(q.from, q.segs, q.grades, { gauge: KINDS[q.kind].gauge, cant: (k) => cantFor(q.kind, k) });
      const s0 = q.s0 ?? 0, s1 = q.s1 ?? path.length, n = clamp(Math.ceil((s1 - s0) / 5), 1, 1500);
      const base = pos.length / 3;
      for (let i = 0; i <= n; i++) {
        const f = frameAt(path, s0 + ((s1 - s0) * i) / n, false, 0.25);
        const z = q.off || 0, ww = q.w || w;
        for (const e of [-ww, ww]) pos.push(f[0] + f[9] * (z + e), f[1], f[2] + f[11] * (z + e));
        if (i) idx.push(base + i * 2 - 2, base + i * 2 - 1, base + i * 2, base + i * 2 - 1, base + i * 2 + 1, base + i * 2);
      }
    }
    this.ribbon.visible = pos.length > 0;
    if (!pos.length) return;
    const g = this.ribbon.geometry;
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx);
  }

  _mark(p, mat = this.mats.node) {
    this.marker.visible = Boolean(p);
    if (!p) return;
    this.marker.material = mat;
    this.marker.position.set(p.x, p.y + 0.3, p.z);
  }

  /** 端と分岐器の目印を作り直す */
  dotsUpdate() {
    this.dots.clear();
    if (!this.on) return;
    const { net } = this.world;
    const add = (p, mat, data) => {
      const m = new THREE.Mesh(this.ball, mat);
      m.position.set(p.x, p.y + 0.3, p.z);
      m.renderOrder = 19;
      m.userData = data;
      this.dots.add(m);
    };
    if (this.tool === "track") for (const q of net.deadEnds()) add(q.node, this.mats.node, { r: 5 });
    if (this.tool === "switch" || this.tool === "track") {
      for (const t of net.turnouts()) {
        const e = net.edges.get(t.node.sw[t.side]) || t.edges[0];
        for (const q of t.edges) {
          const d = q.a === t.node.id && q.aSide === t.side;
          for (let i = 1; i <= 5; i++) {
            const s = Math.min(q.length, 6 + i * 5);
            add(q.path.at(d ? s : q.length - s, {}), q === e ? this.mats.sw : this.mats.off, { r: 3 });
          }
        }
        add(t.node, this.mats.sw, { r: 6 });
      }
    }
  }

  /** 毎フレーム: 目印の大きさを画面上で一定にする */
  frame() {
    if (!this.on) return;
    const c = this.world.camera, k = (2 * Math.tan((c.fov * Math.PI) / 360)) / (this.el.clientHeight || 1);
    const size = (o, r) => o.scale.setScalar(Math.max(0.3, o.position.distanceTo(c.position) * k * r));
    size(this.marker, 11);
    for (const m of this.dots.children) size(m, m.userData.r);
  }

  refresh() {
    if (!this.on || !this.mouse) return;
    this.world.camera.updateMatrixWorld();
    this.hover = null;
    this.hooks.label(null);
    this[`_${this.tool}`]?.();
  }

  _say(html) {
    this.hooks.label(html, this.mouse[0], this.mouse[1]);
  }

  // ---- 線路 ----

  _track() {
    const h = this._end();
    this._mark(h?.p, h && h.kind !== "free" ? this.mats.hi : this.mats.node);
    if (!h) return this._ribbon(null);
    if (!this.from) {
      this._ribbon(null);
      const what = { end: "線路の端から続ける", mid: "ここから分岐する", free: "ここから引き始める" }[h.kind];
      this._say(`<b>${what}</b>`);
      this.hover = { start: h };
      return;
    }
    const plans = this._plan(h);
    if (!plans) return this._ribbon(null);
    const p = plans.main;
    this.ribbon.material = p.errors.length || !p.segs ? this.mats.bad : this.mats.ok;
    this._ribbon(p.segs ? [p, ...(this.opt.double ? [{ ...p, off: KINDS[p.kind].spacing }] : [])] : null);
    const r = p.segs ? `${Number.isFinite(p.rMin) ? `R ${Math.round(p.rMin)} m` : "直線"}　${(p.grade * 1000).toFixed(1)}‰　${p.limit} km/h` : "";
    this._say(`${p.segs ? `<b>${Math.round(p.length)} m</b>　${r}` : ""}${p.errors.map((e) => `<em>${e}</em>`).join("")}`);
    this.hover = { plan: p, from: plans.from, to: plans.to };
  }

  /** from から h への設計。分岐の向きはマウスの側で決める */
  _plan(h) {
    const { net } = this.world, { kind } = this.opt;
    const from = { ...this.from }, to = { ...h.end };
    const p0 = from.node || (from.edge ? from.edge.path.at(from.s, {}) : from);
    const p1 = h.p;
    const face = (end, a, b) => {
      const p = end.edge.path.at(end.s, {});
      end.dir = (b.x - a.x) * Math.cos(p.th) + (b.z - a.z) * Math.sin(p.th) >= 0 ? 1 : -1;
    };
    if (from.edge) face(from, p0, p1);
    if (to.edge) face(to, p1, p0);
    const L = Math.hypot(p1.x - p0.x, p1.z - p0.z);
    if (L < 12) return null;
    if (!to.node && !to.edge) {
      // 高さは勾配の上限に収まる範囲で、地面に合わせる
      const g = KINDS[kind].gMax * 0.75 * L;
      to.y = clamp(to.y, p0.y - g, p0.y + g);
    }
    const main = net.plan(from, to, { kind, radius: this.opt.radius });
    if (!main) return null;
    if (main.length > 6000) main.errors.push("一度に引けるのは 6 km までです");
    for (const q of [from, to]) {
      if (!q.edge) continue;
      if (net.stationAt(q.edge, q.s, 5)) main.errors.push("ホームのあるところでは分岐できません");
      const o = q.edge.path.at(q.s, {});
      if (Math.abs(o.k) > 1 / 1500) main.errors.push("曲線の途中では分岐できません");
      if (this.world.trainOn(q.edge, q.s - 60, q.s + 60)) main.errors.push("列車がいるところでは分岐できません");
    }
    if (from.edge && from.edge === to.edge && Math.abs(from.s - to.s) < 120) main.errors.push("同じ線路の、近すぎる 2 点です");
    main.errors = [...new Set(main.errors)];
    return { main, from, to };
  }

  _clickTrack() {
    if (!this.from) {
      const h = this.hover?.start;
      if (!h) return;
      this.from = { ...h.end };
      if (h.kind !== "free") {
        const k = (h.end.edge || this.world.net.at(h.end.node, -h.end.side)[0]).kind;
        this.opt.kind = k;
        this.hooks.kind?.(k);
      }
      this.refresh();
      return;
    }
    const q = this.hover;
    if (!q?.plan) return;
    if (!q.plan.segs || q.plan.errors.length) return this.hooks.message(q.plan.errors[0] || "ここには引けません", "bad");
    const { net } = this.world;
    this._save();
    const joined = Boolean(q.to.node || q.to.edge);
    const r = net.build(q.from, q.to, q.plan);
    if (!r) {
      this.undoList.pop();
      return this.hooks.message("ここには引けません", "bad");
    }
    let mate = null;
    if (this.opt.double && !q.plan.turnout) {
      mate = net.parallel(r.edge, 1);
      if (!mate) this.hooks.message("この曲線には 2 本目の線路を並べられません", "bad");
    }
    this._changed([r.edge, mate]);
    this.from = joined ? null : r.end;
    this.refresh();
  }

  _changed(edges) {
    const b = { x0: Infinity, x1: -Infinity, z0: Infinity, z1: -Infinity };
    for (const e of edges) {
      if (!e) continue;
      const q = this.world.net.bounds(e);
      b.x0 = Math.min(b.x0, q.x0);
      b.x1 = Math.max(b.x1, q.x1);
      b.z0 = Math.min(b.z0, q.z0);
      b.z1 = Math.max(b.z1, q.z1);
    }
    this.world.changed(Number.isFinite(b.x0) ? b : null);
    this.dotsUpdate();
    this.hooks.changed();
  }

  // ---- 分岐 ----

  _switch() {
    let best = null;
    for (const t of this.world.net.turnouts()) {
      const d = this._near(t.node.x, t.node.y, t.node.z);
      if (d < 26 && (!best || d < best.d)) best = { d, t };
    }
    this._mark(best?.t.node, this.mats.hi);
    if (best) this._say("<b>分岐を切り替える</b>");
    this.hover = best && { turnout: best.t };
  }

  _clickSwitch() {
    const t = this.hover?.turnout;
    if (!t) return;
    if (!this.world.throwSwitch(t.node, t.side)) return this.hooks.message("列車が近くにいるので切り替えられません", "bad");
    this.dotsUpdate();
    this.hooks.changed();
  }

  // ---- 駅 ----

  _station() {
    this._ground();
    const r = this._edge(null, 40);
    this._mark(null);
    this._ribbon(null);
    if (!r) return this._say("線路の上を選んでください");
    const { len } = this.opt.station, e = r.edge;
    let { side } = this.opt.station;
    if (e.pair === side) side = -side; // 複線では外側にだけ置ける
    const L = Math.min(len, e.length - 2), s = clamp(r.s, L / 2 + 0.5, e.length - L / 2 - 0.5);
    const errs = [];
    if (L < 15) errs.push("線路が短すぎます");
    if (e.turnout) errs.push("分岐の途中には置けません");
    for (const st of this.world.net.stations.values()) if (st.edge === e.id && Math.abs(st.s - s) < (st.len + L) / 2 + 3) errs.push("ほかの駅と重なります");
    if (e.path.at(s, {}).k && Math.abs(e.path.at(s, {}).k) > 1 / 380) errs.push("曲線がきつすぎます");
    this.ribbon.material = errs.length ? this.mats.bad : this.mats.ok;
    this._ribbon([{ path: e.path, s0: s - L / 2, s1: s + L / 2, off: side * 3.9, w: 2.2 }]);
    this._say(`<b>ホーム ${Math.round(L)} m</b>${errs.slice(0, 1).map((q) => `<em>${q}</em>`).join("")}`);
    this.hover = { edge: e, s, len: L, side, errs };
  }

  _clickStation() {
    const h = this.hover;
    if (!h?.edge) return;
    if (h.errs.length) return this.hooks.message(h.errs[0], "bad");
    this._save();
    const st = this.world.net.addStation(h.edge, h.s, { name: this.opt.station.name.trim().slice(0, 20), len: h.len, side: h.side });
    if (!st) {
      this.undoList.pop();
      return this.hooks.message("ここには置けません", "bad");
    }
    this._changed([h.edge]);
    this.hooks.message(`「${st.name}」を置きました`);
    this.refresh();
  }

  // ---- 列車 ----

  _train() {
    this._ground();
    const r = this._edge(null, 40);
    this._ribbon(null);
    this._mark(r?.at, this.mats.hi);
    if (!r) return this._say("線路の上を選んでください");
    this._say(`<b>ここに置く</b>`);
    this.hover = { edge: r.edge, s: r.s };
  }

  _clickTrain() {
    const h = this.hover;
    if (!h?.edge) return;
    const t = this.world.addTrain({ ...this.opt.train, edge: h.edge.id, s: h.s, dir: 1 });
    if (typeof t === "string") return this.hooks.message(t, "bad");
    this.hooks.message(`${t.def.name}を置きました。「運転」で乗れます`);
    this.hooks.select(t);
    this.hooks.changed();
  }

  // ---- 撤去 ----

  _remove() {
    this._ground();
    this._mark(null);
    this._ribbon(null);
    let best = null;
    for (const t of this.world.trains) {
      for (const c of t.cars) {
        const p = t.route.frame(t.u + c.c, {});
        const d = this._near(p.x, p.y + 1.5, p.z);
        if (d < 26 && (!best || d < best.d)) best = { d, train: t };
      }
    }
    if (best) {
      this.hover = best;
      this._mark(best.train.route.frame(best.train.u, {}), this.mats.bad);
      return this._say(`<b>列車を片付ける</b>　${best.train.def.name}`);
    }
    const r = this._edge(null, 20);
    if (!r) return this._say("消すものを選んでください");
    this.ribbon.material = this.mats.bad;
    const st = this.world.net.stationAt(r.edge, r.s);
    if (st) {
      this._ribbon([{ path: r.edge.path, s0: st.s - st.len / 2, s1: st.s + st.len / 2, off: st.side * 3.9, w: 2.2 }]);
      this.hover = { station: st, edge: r.edge };
      return this._say(`<b>駅を撤去する</b>　${escape(st.name)}`);
    }
    this._ribbon([{ path: r.edge.path }]);
    this.hover = { edge: r.edge };
    this._say(`<b>線路を撤去する</b>　${Math.round(r.edge.length)} m`);
  }

  _clickRemove() {
    const h = this.hover;
    if (!h) return;
    const { net } = this.world;
    if (h.train) {
      this.world.removeTrain(h.train);
      this.hooks.select(null);
      this.hooks.changed();
    } else if (h.station) {
      this._save();
      net.stations.delete(h.station.id);
      net.version++;
      this._changed([h.edge]);
    } else if (h.edge) {
      if (this.world.trainOn(h.edge)) return this.hooks.message("列車がいる線路は撤去できません", "bad");
      this._save();
      const b = h.edge;
      for (const e of net.edges.values()) {
        // 複線の相手は、単独の線路に戻す
        if (e !== b && e.pair && b.pair && e.kind === b.kind && near(e, b)) {
          e.pair = 0;
          e.rev++;
        }
      }
      net.removeEdge(b);
      this._changed([b]);
    }
    this.cancel();
  }

  click() {
    this.refresh();
    const name = this.tool[0].toUpperCase() + this.tool.slice(1);
    this[`_click${name}`]?.();
  }

  // ---- 元に戻す ----

  snapshot() {
    return JSON.stringify({ net: this.world.net.toJSON(), trains: this.world.trains.map((t) => t.toJSON()) });
  }

  _save() {
    this.undoList.push(this.snapshot());
    if (this.undoList.length > 40) this.undoList.shift();
    this.redoList = [];
  }

  undo() {
    this._swap(this.undoList, this.redoList);
  }

  redo() {
    this._swap(this.redoList, this.undoList);
  }

  _swap(from, to) {
    const s = from.pop();
    if (!s) return;
    const now = JSON.parse(this.snapshot());
    to.push(JSON.stringify(now));
    const d = JSON.parse(s);
    // 列車は、いまいる線路が残っていればその場に、無ければ記録した位置に戻す
    const ids = new Set(d.net.edges.map((e) => e.id));
    const trains = now.trains.map((t, i) => (ids.has(t.edge) ? t : d.trains[i])).filter(Boolean);
    this.restore({ net: d.net, trains });
    this.cancel();
  }

  restore(d) {
    const net = Network.fromJSON(d.net);
    this.world.setNetwork(net);
    for (const t of d.trains || []) this.world.addTrain(t);
    this.dotsUpdate();
    this.hooks.select(null);
    this.hooks.changed();
  }
}

const near = (a, b) => {
  const p = a.path.at(a.length / 2, {});
  return b.path.nearest(p.x, p.z).d < 5;
};
const escape = (s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export { escape };
