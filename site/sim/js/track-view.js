// 線路と沿線設備の描画
//
// 線路を PIECE (m) ごとに分け、カメラに近い区間だけ形を作る（LOD 0: 締結装置まで、1: まくらぎまで、2: レールと路盤だけ）。
import * as THREE from "three";
import { Builder, disposeGroup, frameAt, frameMatrix } from "./kit.js";
import { FORMATION, PLATFORM_EDGE, PLATFORM_TOP, PLATFORM_WIDTH, inTunnel, natural, structureAt, structures } from "./ground.js";
import { KINDS, deckAt } from "./network.js";
import { buildTurnout, layout, zones } from "./turnout.js";

const PIECE = 80;
const MAST_PITCH = 50;
const RANGE = [130, 620, 3200];
const FINE = 14; // 締結装置まで描く区間の数の上限（駅のように線路が並ぶ所で、遠い方を 1 段粗くする）

export class TrackView {
  constructor(scene, kits, ground) {
    this.scene = scene;
    this.dim = new Map(); // トンネルの中の材質
    this.kits = kits; // {narrow, standard, slab, turnout, viaduct, catenary, station, tunnel, misc}
    this.ground = ground;
    this.root = new THREE.Group();
    this.root.name = "tracks";
    scene.add(this.root);
    this.pieces = new Map();
    this.wire = new THREE.LineBasicMaterial({ color: 0x3a3430 });
    this.faces = new Map();
    this.scale = 1; // 画質による距離の倍率
    this.gantries = []; // 門形架線柱 [x, y, z, 向き, 左の柱, 右の柱, [中間の柱, ...]]（横の位置は中心から右へ m）
    this.ready = null; // (x, z) → そこの地面の細かいデータがあるか（分けて読む路線）
  }

  /** 線路網が変わったあとに呼ぶ */
  sync(net) {
    this.net = net;
    const zoneOf = new Map();
    const want = new Map();
    for (const t of net.turnouts()) {
      const p = this._turnout(t);
      if (!p) continue;
      for (const z of zones(p.turnout)) {
        if (!zoneOf.has(z.edge)) zoneOf.set(z.edge, []);
        zoneOf.get(z.edge).push(z);
      }
      want.set(p.key, p);
    }
    const o = {};
    for (const e of net.edges.values()) {
      const n = Math.max(1, Math.round(e.length / PIECE));
      const zs = zoneOf.get(e.id) || [];
      const st = net.stationsOn(e);
      for (let i = 0; i < n; i++) {
        const s0 = (e.length * i) / n, s1 = (e.length * (i + 1)) / n;
        const hit = (q0, q1) => q1 > s0 - 0.5 && q0 < s1 + 0.5;
        const near = st.filter((q) => hit(q.s - q.len / 2 - 60, q.s + q.len / 2 + 60));
        const zone = zs.filter((z) => hit(z.s0, z.s1));
        const k = `e:${e.id}.${e.rev}:${i}/${n}:${zone.map((z) => z.s0.toFixed(1) + z.s1.toFixed(1) + z.rail).join()}:${near.map((q) => [q.id, q.s.toFixed(1), q.len, q.side, q.name].join()).join()}`;
        e.path.at((s0 + s1) / 2, o);
        want.set(k, { key: k, edge: e, s0, s1, zone, stations: near, x: o.x, y: o.y, z: o.z, r: (s1 - s0) / 2 });
      }
    }
    for (const n of net.deadEnds()) {
      const e = net.at(n.node, -n.side)[0];
      const k = `b:${n.node.id}:${n.side}:${e.id}.${e.rev}`;
      want.set(k, { key: k, stop: n, kind: e.kind, x: n.node.x, y: n.node.y, z: n.node.z, r: 3 });
    }
    // 門形架線柱は、4 基ずつまとめて描く
    for (let i = 0; i < this.gantries.length; i += 4) {
      const l = this.gantries.slice(i, i + 4), c = l[l.length >> 1];
      want.set(`g:${i}`, { key: `g:${i}`, gantry: l, x: c[0], y: c[1], z: c[2], r: Math.min(400, Math.max(...l.map((q) => Math.hypot(q[0] - c[0], q[2] - c[2]))) + 20) });
    }
    for (const [k, p] of this.pieces) {
      if (want.has(k)) continue;
      for (const g of p.lods || []) if (g) disposeGroup(g);
      this.pieces.delete(k);
    }
    for (const [k, p] of want) if (!this.pieces.has(k)) this.pieces.set(k, { ...p, lods: [null, null, null], shown: -1 });
  }

  _turnout(t) {
    const L = layout(this.net, t);
    if (!L) return null;
    const key = `t:${t.node.id}:${t.side}:${L.main.id}.${L.main.rev}:${L.branch.id}.${L.branch.rev}:${L.open}`;
    return { key, turnout: L, x: t.node.x, y: t.node.y, z: t.node.z, r: 30 };
  }

  /** 分岐器 node の向きだけが変わったとき */
  switched(node) {
    for (const [k, p] of this.pieces) {
      if (!p.turnout || !k.startsWith(`t:${node.id}:`)) continue;
      const side = Number(k.split(":")[2]);
      const q = this._turnout({ node, side, edges: this.net.at(node, side) });
      if (!q || q.key === k) continue;
      for (const g of p.lods) if (g) disposeGroup(g);
      this.pieces.delete(k);
      this.pieces.set(q.key, { ...q, lods: [null, null, null], shown: -1 });
    }
  }

  /** 作る量を budget (ms) で抑えながら、見える区間をそろえる。まだ残っていれば true */
  update(cam, budget = 5) {
    const todo = [], close = [];
    for (const p of this.pieces.values()) {
      p.d = Math.max(0, Math.hypot(p.x - cam.x, p.y - cam.y, p.z - cam.z) - p.r) / this.scale;
      if (p.d < RANGE[0]) close.push(p.d);
    }
    const fine = close.length > FINE ? close.sort((a, b) => a - b)[FINE] : RANGE[0];
    for (const p of this.pieces.values()) {
      const d = p.d;
      let want = d < fine ? 0 : d < RANGE[1] ? 1 : d < RANGE[2] ? 2 : -1;
      // 切り替わりのちらつきを防ぐ
      if (p.shown >= 0 && want >= 0 && want !== p.shown && Math.abs(d - [fine, ...RANGE.slice(1)][Math.min(want, p.shown)]) < 12) want = p.shown;
      if (want >= 0 && !p.lods[want]) {
        if (this.ready && !this.ready(p.x, p.z)) continue;
        todo.push({ p, want, d });
        const alt = [0, 1, 2].filter((i) => p.lods[i]).sort((a, b) => Math.abs(a - want) - Math.abs(b - want))[0];
        this._show(p, alt ?? -1);
      } else this._show(p, want);
      for (let i = 0; i < 3; i++) {
        if (p.lods[i] && p.shown !== i && d > RANGE[i] * 1.35 + 60) {
          disposeGroup(p.lods[i]);
          p.lods[i] = null;
        }
      }
    }
    todo.sort((a, b) => a.d - b.d);
    const t0 = performance.now();
    for (const q of todo) {
      q.p.lods[q.want] = this._build(q.p, q.want);
      this.root.add(q.p.lods[q.want]);
      this._show(q.p, q.want);
      if (performance.now() - t0 > budget) break;
    }
    return todo.length > 1;
  }

  /** トンネルの中の材質: 日光が届かず（影の計算の範囲の外でも）、まわりの光も弱い */
  _inside(mat) {
    if (!mat.isMeshStandardMaterial) return mat;
    let m = this.dim.get(mat);
    if (!m) {
      m = mat.clone();
      m.envMap = this.scene.environment;
      m.envMapIntensity = 0.28;
      m.onBeforeCompile = (s) => {
        s.fragmentShader = s.fragmentShader.replace("#include <lights_fragment_begin>", THREE.ShaderChunk.lights_fragment_begin.replace("( NUM_DIR_LIGHTS > 0 )", "( 0 > 1 )"));
      };
      m.customProgramCacheKey = () => "tunnel";
      this.dim.set(mat, m);
    }
    return m;
  }

  _show(p, i) {
    p.shown = i;
    p.lods.forEach((g, k) => g && (g.visible = k === i));
  }

  _build(p, lod) {
    const b = new Builder({ x: p.x, y: p.y, z: p.z }, lod === 2);
    const extra = [];
    if (p.turnout) {
      const e = p.turnout.main;
      buildTurnout(b, p.turnout, this.kits[e.kind], this.kits.turnout, lod === 0);
    } else if (p.stop) this._stop(b, p, lod);
    else if (p.gantry) lod < 2 && this._gantry(b, p, lod);
    else {
      this._track(b, p, lod);
      this._structure(b, p, lod);
      if (KINDS[p.edge.kind].electric && lod < 2) this._catenary(b, p, lod, extra);
      this._station(b, p, lod, extra);
      if (lod === 0) this._signs(b, p, extra);
    }
    const g = b.finish({ cast: lod < 2, receive: lod < 2 });
    if (p.edge && [p.s0 + 1, (p.s0 + p.s1) / 2, p.s1 - 1].every((s) => inTunnel(structureAt(p.edge, s).type))) g.traverse((m) => m.isMesh && (m.material = this._inside(m.material)));
    for (const x of extra) {
      x.matrixAutoUpdate = false;
      x.updateMatrix();
      g.add(x);
    }
    g.updateMatrixWorld(true);
    return g;
  }

  // ---- 軌道 ----

  _track(b, p, lod) {
    const e = p.edge, kit = this.kits[e.kind], K = kit.extras, path = e.path;
    const P = lod === 0 ? kit.parts : lod === 1 ? kit.lod : this._plain(kit);
    const F = FORMATION[e.kind];
    const inZone = (s, rail) => p.zone.some((z) => s > z.s0 && s < z.s1 && (rail === undefined || z.rail === rail));
    // 遠くでは部品を引き伸ばして数を減らす
    const mul = lod === 2 ? 4 : 1;
    const step = K.module * mul;
    // 区間の切れ目に合うよう、わずかに伸び縮みさせる
    const n = Math.max(1, Math.round((p.s1 - p.s0) / step)), l = (p.s1 - p.s0) / n, sx = l / K.module;
    const flat = new Map(), roll = new Map();
    const get = (map, s, r) => {
      const k = Math.round(s * 1000);
      let f = map.get(k);
      if (!f) map.set(k, (f = frameAt(path, s, r)));
      return f;
    };
    for (let i = 0; i < n; i++) {
      const s = p.s0 + i * l, mid = s + l / 2;
      const zone = p.zone.find((z) => mid > z.s0 && mid < z.s1);
      const fr = (x) => get(roll, s + x, true);
      for (const [name, side] of [["Rail_L", -1], ["Rail_R", 1]]) if (!inZone(mid, side)) b.bend(P[name], fr, { sx, dz: side * K.rail_y });
      // 路盤: 上はカントで傾け、底は水平のまま
      const bed = zone && e.kind === "slab" ? (lod === 0 ? this.kits.standard.parts : this.kits.standard.lod).Bed : P.Bed;
      const drop = zone?.branch ? -0.008 : 0;
      const c = p.edge.kMax > 1e-6 && !e.turnout;
      b.bend(bed, fr, {
        sx: zone && e.kind === "slab" ? l / this.kits.standard.extras.module : sx, dy: drop,
        adjust: c ? (v, f) => {
          // 底に近い頂点ほど、傾きを打ち消す
          const w = Math.min(1, Math.max(0, (v[1] + F) / 0.35));
          if (w < 1) {
            const tilt = -f[10] * v[2]; // 傾きで下がった量
            v[1] += (1 - w) * tilt;
          }
        } : null,
      });
    }
    if (lod === 2) return;
    // まくらぎ（スラブでは締結装置）
    const pitch = K.pitch, i0 = Math.ceil(p.s0 / pitch - 0.5), m = new THREE.Matrix4();
    for (let i = i0; (i + 0.5) * pitch < p.s1; i++) {
      const s = (i + 0.5) * pitch;
      if (inZone(s)) continue;
      b.put(P.Sleeper, frameMatrix(frameAt(path, s), b.origin, 0, 0, 0, {}, m));
    }
    if (K.slab) {
      for (let i = Math.floor(p.s0 / K.slab); i * K.slab < p.s1; i++) {
        const s = i * K.slab;
        if (s < p.s0 || inZone(s + 0.2) || inZone(s + K.slab - 0.2) || s + K.slab > e.length + 0.6) continue;
        const f = frameAt(path, s + K.slab / 2);
        b.put(P.SlabPanel, frameMatrix(f, b.origin, -K.slab / 2, 0, 0, {}, m));
      }
    }
    const J = KINDS[e.kind].joints;
    if (J && lod === 0 && P.Joint_L) {
      for (let i = Math.ceil(p.s0 / J); i * J < p.s1; i++) {
        const s = i * J;
        if (s < 1 || inZone(s)) continue;
        const f = frameAt(path, s);
        b.put(P.Joint_L, frameMatrix(f, b.origin, 0, 0, -K.rail_y, {}, m));
        b.put(P.Joint_R, frameMatrix(f, b.origin, 0, 0, K.rail_y, {}, m));
      }
    }
  }

  /** 遠くの区間用: レールの材質を 1 つにまとめたもの */
  _plain(kit) {
    if (kit.plain) return kit.plain;
    const one = (l) => l.map((q) => ({ ...q, mat: kit.materials.get("Track_RailFoot") || q.mat }));
    return (kit.plain = { ...kit.lod, Rail_L: one(kit.lod.Rail_L), Rail_R: one(kit.lod.Rail_R) });
  }

  // ---- 高架橋・トンネル ----

  _structure(b, p, lod) {
    const e = p.edge, F = FORMATION[e.kind];
    const V = this.kits.viaduct, T = this.kits.tunnel;
    const VP = lod === 0 ? V.parts : V.lod, TP = lod === 0 ? T.parts : T.lod;
    const pair = e.pair; // 相手の線路がいる側（+1 右）
    const m = new THREE.Matrix4();
    // 床版の端までの幅。-1 は高欄のある端
    const wide = (s, side) => {
      if (e.deck && s >= e.deck[0][0] && s <= e.deck[e.deck.length - 1][0]) return deckAt(e, s)[side < 0 ? 0 : 1];
      const st = p.stations.find((t) => !t.own && t.side === side && Math.abs(s - t.s) < t.len / 2 + 2);
      return st ? PLATFORM_EDGE[e.kind] + PLATFORM_WIDTH + 0.4 : side === pair ? 2.15 : -1;
    };
    for (const q of structures(e)) {
      if ((q.type !== "viaduct" && q.type !== "tunnel") || q.s1 <= p.s0 || q.s0 >= p.s1) continue;
      const a = Math.max(q.s0, p.s0), c = Math.min(q.s1, p.s1);
      const M = 2.5, n = Math.max(1, Math.round((c - a) / (lod === 2 ? 10 : M))), l = (c - a) / n;
      const span = q.type === "viaduct" && e.spans?.length ? (s) => e.spans.find(([u, v]) => s > u && s < v) : () => null;
      for (let i = 0; i < n; i++) {
        const s = a + i * l, sx = l / M;
        const fr = (x) => frameAt(e.path, s + x, false, q.type === "viaduct" ? -F : 0);
        const long = span(s + l / 2);
        for (const side of [-1, 1]) {
          const opt = { sx, turn: side > 0, len: M };
          if (q.type === "viaduct") {
            const mid = wide(s + l / 2, side);
            if (mid < 0) b.bend(VP.DeckOuter, fr, opt);
            else if (mid > 0.02) {
              // 幅の変わる所は、両端の幅で台形にする
              const w0 = wide(s + 0.01, side), w1 = wide(s + l - 0.01, side), u0 = w0 < 0 ? mid : w0, u1 = w1 < 0 ? mid : w1;
              if (Math.abs(u1 - u0) < 0.01) b.bend(VP.DeckInner, fr, { ...opt, sz: mid / 2.15 });
              else b.bend(VP.DeckInner, (x) => Object.assign(fr(x), { w: (u0 + ((u1 - u0) * x) / l) / 2.15 }), { ...opt, adjust: (v, f) => (v[2] *= f.w) });
            }
            if (long) b.bend(VP.Girder, fr, opt);
          } else {
            if (!pair) b.bend(TP.Lining, fr, opt);
            else if (side !== pair) b.bend(TP.LiningPair, fr, opt);
            // 床（地面は山の上にあるので、床版で受ける）
            b.bend(VP.DeckInner, fr, { ...opt, dy: -F, sz: side === pair ? 1 : 2.75 / 2.15 });
          }
        }
      }
      if (q.type === "viaduct") {
        for (const s of this._piers(e, a, c, V.extras.pier_pitch)) {
          if (span(s)) continue;
          const f = upright(frameAt(e.path, s, false, -F));
          if (this._blocked(e, f)) continue;
          const w = [wide(s, -1), wide(s, 1)];
          const col = (z, turn) => {
            const h = f[1] - V.extras.cap_bottom - this.ground.height(f[0] + f[9] * z, f[2] + f[11] * z);
            if (h > 0.2) b.put(VP.Column, frameMatrix(f, b.origin, 0, -V.extras.cap_bottom, z, { turn, sy: h + 0.4 }, m));
          };
          if (w[0] >= 0 && w[1] >= 0 && w[0] + w[1] > 2) col(0, false); // 両側とも床版が続く線路は、真下に柱
          for (const side of [-1, 1]) {
            const turn = side > 0, x = w[turn ? 1 : 0];
            if (x < 0) {
              b.put(VP.CapOuter, frameMatrix(f, b.origin, 0, 0, 0, { turn }, m));
              col(side * V.extras.column_y, turn);
            } else if (x > 0.05) {
              b.put(VP.CapInner, frameMatrix(f, b.origin, 0, 0, 0, { turn, sz: x / 2.15 }, m));
              if (x > 3.2 && (turn || !e.deck)) col(side * (x - 0.5), turn); // 広い床版（ホームの下）の中ほど
            }
          }
        }
        // 長い径間: 決められた位置に、壁の橋脚
        for (const [, , at] of e.spans || []) {
          for (const s of at) {
            if (s < a || s >= c) continue;
            const f = upright(frameAt(e.path, s, false, -F)), top = V.extras.wall_top;
            const h = f[1] - top - this.ground.height(f[0], f[2]);
            for (const side of [-1, 1]) {
              const x = wide(s, side), turn = side > 0;
              b.put(VP.PierHead, frameMatrix(f, b.origin, 0, 0, 0, { turn, sz: x < 0 ? 1 : x / 3.1 }, m));
              if (h > 0.2) b.put(VP.PierWall, frameMatrix(f, b.origin, 0, -top, 0, { turn, sy: h + 1.5, sz: x < 0 ? 1 : x / 2.3 }, m));
            }
          }
        }
      } else {
        // 坑門。この線路の途中で始まる・終わるところだけ
        for (const [s, d] of [[q.s0, 1], [q.s1, -1]]) {
          if (s < p.s0 - 1e-6 || s >= p.s1 || s < 0.01 || s > e.length - 0.01) continue;
          const f = (x) => frameAt(e.path, s + x, false);
          const part = pair ? TP.PortalPair : TP.Portal, L = 1.5;
          for (const side of [-1, 1]) {
            // 坑口の手前まで床版を延ばし、地面との継ぎ目をふさぐ
            b.bend(VP.DeckInner, (x) => f(d > 0 ? x - L : x), { sx: L / 2.5, turn: side > 0, len: 2.5, dy: -F, sz: 1 });
            if (side === pair) continue;
            const turn = d < 0;
            // d > 0 で左半分ならそのまま。右半分は左右を裏返す
            b.bend(part, turn ? (x) => f(x) : f, { turn, len: 0, mirror: (side > 0) !== turn });
          }
        }
      }
    }
  }

  /** 橋脚の位置。並んで走る線路どうしで横にそろうよう、線路の距離ではなく、決まった向きの物差しの目盛りに置く */
  _piers(e, a, c, pitch) {
    const o = {}, out = [];
    const th = Math.round(e.path.at((a + c) / 2, o).th / (Math.PI / 18)) * (Math.PI / 18), cx = Math.cos(th), cz = Math.sin(th);
    const at = (s) => (e.path.at(s, o), (o.x * cx + o.z * cz) / pitch);
    const p0 = at(a), p1 = at(c), d = Math.sign(p1 - p0) || 1;
    for (let k = d > 0 ? Math.ceil(p0) : Math.floor(p0); d > 0 ? k < p1 : k > p1; k += d) {
      let s = a + ((c - a) * (k - p0)) / (p1 - p0);
      for (let i = 0; i < 3; i++) s += (k - at(s)) * pitch * d;
      if (s >= a && s < c) out.push(s);
    }
    return out;
  }

  /** 門形架線柱 */
  _gantry(b, p, lod) {
    const kit = this.kits.catenary, P = lod === 0 ? kit.parts : kit.lod, m = new THREE.Matrix4();
    for (const [x, y, z, th, l, r, mid = []] of p.gantry) {
      const c = Math.cos(th), s = Math.sin(th), f = [x, y, z, c, 0, s, 0, 1, 0, -s, 0, c];
      for (const o of [l, r, ...mid]) b.put(P.GantryColumn, frameMatrix(f, b.origin, 0, 0, o, {}, m));
      const n = Math.max(1, Math.round(r - l)), w = (r - l) / n;
      for (let i = 0; i < n; i++) b.put(P.GantryBeam, frameMatrix(f, b.origin, 0, 0, l + (i + 0.5) * w, { sz: w }, m));
    }
  }

  /** 橋脚の足元に、下を通るほかの線路があるか */
  _blocked(e, f) {
    for (const q of this.net.edges.values()) {
      if (q === e || q.kind === e.kind) continue;
      const bb = this.net.bounds(q);
      if (f[0] < bb.x0 - 8 || f[0] > bb.x1 + 8 || f[2] < bb.z0 - 8 || f[2] > bb.z1 + 8) continue;
      if (q.path.nearest(f[0], f[2]).d < 6.2) return true;
    }
    return false;
  }

  // ---- 架線 ----

  /** 電車線の支持点 [{s, mast, stagger}]。線路全体で決めて、区間の切れ目でずれないようにする */
  _supports(e) {
    if (e._sup && e._supRev === e.rev && e._supSt === this.net.version) return e._sup;
    const st = this.net.stationsOn(e);
    const out = [];
    // a〜b を MAST_PITCH ごとに分ける。線路の端には柱を立てない
    const fill = (a, b, open = false) => {
      const n = Math.max(1, Math.round((b - a) / MAST_PITCH)), l = (b - a) / n;
      for (let i = out.length ? 1 : 0; i <= n - (open ? 1 : 0); i++) {
        const s = a + i * l;
        const { type: t, bare } = structureAt(e, s);
        const roof = st.some((q) => Math.abs(s - q.s) < q.len / 2 + 1);
        out.push({ s, mast: s > 0.1 && s < e.length - 0.1 && !inTunnel(t) && !bare && !roof && !e.turnout, z: (out.length % 2 ? 1 : -1) * 0.2 });
      }
    };
    if (e.sup?.length) {
      // 決められた支持点: 0 駅の梁、1 左の柱、2 右の柱、3 門形からの吊り
      const S = e.sup, end = S[S.length - 1][0];
      if (S[0][0] > 0.5) fill(0, Math.max(0.5, S[0][0] - (S[0][0] > 70 ? MAST_PITCH : 0)));
      for (const [s, kind] of S) {
        const last = out[out.length - 1];
        if (last && s - last.s > MAST_PITCH * 1.6) fill(last.s, s, true); // 決められた範囲と範囲の間
        out.push({ s, mast: kind === 1 || kind === 2, side: kind === 1 ? -1 : kind === 2 ? 1 : 0, drop: kind === 3, z: kind === 3 ? 0 : (out.length % 2 ? 1 : -1) * 0.2 });
      }
      if (end < e.length - 0.5) fill(end, e.length);
    } else fill(0, e.length);
    e._sup = out;
    e._supRev = e.rev;
    e._supSt = this.net.version;
    return out;
  }

  _catenary(b, p, lod, extra) {
    const e = p.edge, kit = this.kits.catenary, P = lod === 0 ? kit.parts : kit.lod, X = kit.extras;
    const sup = this._supports(e), usual = e.pair > 0 ? -1 : e.pair < 0 ? 1 : -1; // 柱を立てる側
    const m = new THREE.Matrix4();
    const pts = [];
    const v = (f, y, z) => pts.push(f[0] + f[6] * y + f[9] * z - b.origin.x, f[1] + f[7] * y + f[10] * z - b.origin.y, f[2] + f[8] * y + f[11] * z - b.origin.z);
    for (let i = 0; i < sup.length; i++) {
      const q = sup[i], side = q.side || usual;
      if (q.drop && q.s >= p.s0 && q.s < p.s1) b.put(P.GantryDrop, frameMatrix(frameAt(e.path, q.s, false), b.origin, 0, 0, 0, {}, m));
      if (q.mast && q.s >= p.s0 && q.s < p.s1) {
        const pull = q.z * side > 0;
        b.put(pull ? P.MastPull : P.MastPush, frameMatrix(frameAt(e.path, q.s, false), b.origin, 0, 0, 0, { turn: side > 0 }, m));
      }
      const r = sup[i + 1];
      if (!r || r.s <= p.s0 || q.s >= p.s1) continue;
      // 径間を 10 に分け、ちょう架線は放物線、電車線はほぼ水平に
      const N = 10, low = inTunnel(structureAt(e, q.s).type) && inTunnel(structureAt(e, r.s).type) ? 0.45 : X.messenger - X.contact;
      const at = (j) => {
        const u = j / N, s = q.s + (r.s - q.s) * u, z = q.z + (r.z - q.z) * u;
        const f = frameAt(e.path, s, false);
        // 曲線では弦を張るので、弧との差だけ内側へ寄る
        return { f, s, z, top: X.contact + low - 4 * Math.min(0.55, low * 0.6) * u * (1 - u) };
      };
      let a = at(0);
      for (let j = 0; j < N; j++) {
        const c = at(j + 1);
        const mid = (a.s + c.s) / 2;
        if (mid >= p.s0 && mid < p.s1) {
          v(a.f, X.contact, a.z); v(c.f, X.contact, c.z);
          v(a.f, a.top, a.z); v(c.f, c.top, c.z);
          if (lod === 0 && j) { v(a.f, a.top, a.z); v(a.f, X.contact, a.z); }
          if (q.mast && r.mast && (r.side || usual) === side) {
            const [y1, y2, zz] = X.feeder, u = j / N, w = (j + 1) / N;
            for (const y of [y1, y2]) {
              v(a.f, zz - 1.6 * u * (1 - u), side * y);
              v(c.f, zz - 1.6 * w * (1 - w), side * y);
            }
          }
        }
        a = c;
      }
    }
    if (pts.length) {
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
      extra.push(new THREE.LineSegments(g, this.wire));
    }
  }

  // ---- 駅 ----

  _station(b, p, lod, extra) {
    const e = p.edge, kit = this.kits.station, P = lod === 0 ? kit.parts : kit.lod;
    const F = FORMATION[e.kind], top = PLATFORM_TOP[e.kind], edge = PLATFORM_EDGE[e.kind];
    const sy = (top + F + 0.05) / 1.75;
    const m = new THREE.Matrix4();
    for (const st of p.stations) {
      if (st.own) continue; // 専用モデルの駅
      const a = st.s - st.len / 2, n = Math.max(1, Math.round(st.len / 2.5)), l = st.len / n;
      const side = st.side, turn = side > 0;
      for (let i = 0; i < n; i++) {
        const s = a + i * l;
        if (s + l / 2 < p.s0 || s + l / 2 >= p.s1) continue;
        b.bend(P.Platform, (x) => frameAt(e.path, s + x, false, top), { sx: l / 2.5, len: 2.5, turn, dz: side * edge, sy: 1, adjust: (v) => { if (v[1] < 0) v[1] *= sy; } });
      }
      const at = (s) => frameAt(e.path, s, false, top);
      const here = (s) => s >= p.s0 && s < p.s1;
      for (const s of [a, a + st.len]) if (here(s)) b.put(P.PlatformEnd, frameMatrix(at(s), b.origin, 0, 0, side * edge, { turn, sy }, m));
      if (lod === 2) continue;
      // 上屋: 新幹線はホーム全長、在来線は中ほどだけ
      const roof = KINDS[e.kind].electric ? Math.floor(st.len / 10) : Math.max(1, Math.floor(st.len / 30));
      for (let i = 0; i < roof; i++) {
        const s = st.s + (i - roof / 2) * 10;
        if (here(s + 5)) b.put(P.Canopy, frameMatrix(at(s + 5), b.origin, turn ? 5 : -5, 0, side * edge, { turn }, m));
        if (here(s + 5) && i % 2 === 0) b.put(P.Bench, frameMatrix(at(s + 5), b.origin, 0, 0, side * (edge + 3.45), { turn }, m));
      }
      const boards = Math.max(1, Math.round(st.len / 55));
      for (let i = 0; i < boards; i++) {
        const s = st.s + ((i + 0.5) / boards - 0.5) * st.len + (roof % 2 ? 3 : 2);
        if (!here(s)) continue;
        const f = frameMatrix(at(s), b.origin, 0, 0, side * (edge + 3.3), { turn }, m);
        b.put(P.NameBoard, f);
        for (const q of P.NameFace) {
          const face = new THREE.Mesh(q.geometry.clone(), this._face(st));
          face.position.setFromMatrixPosition(f);
          face.quaternion.setFromRotationMatrix(f);
          extra.push(face);
        }
      }
    }
  }

  /** 駅名標の絵 */
  _face(st) {
    const names = this._neighbors(st);
    const k = `${st.name}|${names.join("|")}`;
    if (this.faces.has(k)) return this.faces.get(k);
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 560;
    const g = c.getContext("2d");
    g.fillStyle = "#fbfbf8";
    g.fillRect(0, 0, 1024, 560);
    g.fillStyle = "#14784a";
    g.fillRect(0, 392, 1024, 44);
    g.fillStyle = "#1a1a1a";
    g.textAlign = "center";
    g.textBaseline = "middle";
    const font = (s, w = 700) => `${w} ${s}px "Hiragino Kaku Gothic ProN","Noto Sans JP","Noto Sans CJK JP","Yu Gothic",sans-serif`;
    let s = 190;
    g.font = font(s);
    while (g.measureText(st.name).width > 900 && s > 40) g.font = font((s -= 6));
    g.fillText(st.name, 512, 210);
    g.font = font(58, 600);
    g.textAlign = "left";
    if (names[0]) g.fillText(names[0], 40, 496, 440);
    g.textAlign = "right";
    if (names[1]) g.fillText(names[1], 984, 496, 440);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    t.anisotropy = 8;
    const m = new THREE.MeshStandardMaterial({ map: t, roughness: 0.4 });
    this.faces.set(k, m);
    return m;
  }

  /** 線路をたどって、両隣の駅の名前を調べる（[ホームから見て左, 右]） */
  _neighbors(st) {
    const walk = (d) => {
      let e = this.net.edges.get(st.edge), dir = d, s = st.s;
      for (let i = 0; i < 60; i++) {
        const c = this.net.stationsOn(e).filter((q) => q.name !== st.name && (i || (q.s - s) * dir > 0)).sort((a, b) => (a.s - b.s) * dir)[0];
        if (c) return c.name;
        const n = this.net.next(e, dir);
        if (!n) return "";
        ({ edge: e, dir } = n);
        s = 0;
      }
      return "";
    };
    // 左側のホームから線路を向くと、線路の +s は右手
    return st.side < 0 ? [walk(-1), walk(1)] : [walk(1), walk(-1)];
  }

  // ---- 車止め・標識 ----

  _stop(b, p, lod) {
    const { node, side } = p.stop;
    const kit = this.kits.misc, P = lod === 0 ? kit.parts : kit.lod;
    const e = this.net.at(node, -side)[0];
    if (!e) return;
    const atB = e.b === node.id && e.bSide === -side;
    const f = frameAt(e.path, atB ? e.length : 0);
    if (!atB) for (const i of [3, 4, 5, 9, 10, 11]) f[i] = -f[i];
    b.put(P[p.kind === "narrow" ? "BufferStopNarrow" : "BufferStopStandard"], frameMatrix(f, b.origin, -1.9));
  }

  _signs(b, p, extra) {
    const e = p.edge, kit = this.kits.misc;
    if (e.turnout) return;
    const lim = e.limits;
    for (let i = 0; i < lim.length; i++) {
      for (const d of [1, -1]) {
        const prev = lim[i - d], q = lim[i];
        const s = d > 0 ? q.s0 : q.s1;
        if (!prev || prev.v <= q.v || s < p.s0 || s >= p.s1 || inTunnel(structureAt(e, s).type)) continue;
        if (p.stations.some((t) => Math.abs(t.s - s) < t.len / 2 + 2)) continue;
        // 進む向きの左側に、こちら（−x）向きに立てる。複線では外側の線路の側だけ
        const side = -d;
        if (e.pair && side === e.pair) continue;
        const f = frameAt(e.path, s, false, -FORMATION[e.kind] + (KINDS[e.kind].electric ? 0 : 0.02));
        const z = side * 2.45;
        // 標識の面は GLB で +z 向き。線路の手前を向くよう、枠を −90° 回す
        const g = f.slice();
        for (let k = 0; k < 3; k++) {
          g[3 + k] = f[9 + k] * d;
          g[9 + k] = -f[3 + k] * d;
        }
        for (let k = 0; k < 3; k++) g[k] += f[9 + k] * z;
        const m = frameMatrix(g, b.origin);
        b.put(kit.parts.SignPost, m);
        for (const r of kit.parts.SignFace) {
          const face = new THREE.Mesh(r.geometry.clone(), this._speed(q.v));
          face.position.setFromMatrixPosition(m);
          face.quaternion.setFromRotationMatrix(m);
          extra.push(face);
        }
      }
    }
  }

  _speed(v) {
    const k = `v${v}`;
    if (this.faces.has(k)) return this.faces.get(k);
    const c = document.createElement("canvas");
    c.width = c.height = 256;
    const g = c.getContext("2d");
    g.fillStyle = "#f4c81c";
    g.fillRect(0, 0, 256, 256);
    g.fillStyle = "#111";
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.font = `800 ${v > 99 ? 124 : 168}px Arial, sans-serif`;
    g.fillText(String(v), 128, 138);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    t.flipY = false;
    const m = new THREE.MeshStandardMaterial({ map: t, roughness: 0.5 });
    this.faces.set(k, m);
    return m;
  }
}

/** 上の向きを鉛直に直す（橋脚・柱） */
function upright(f) {
  const l = Math.hypot(f[3], f[5]) || 1;
  f[3] /= l;
  f[5] /= l;
  f[4] = f[6] = f[8] = 0;
  f[7] = 1;
  return f;
}
