// 地図: いま乗っている列車のまわりを映すミニマップと、路線の全体を見る全体マップ
import { clamp } from "./curve.js";
import { natural, land } from "./ground.js";
import { fits } from "./vehicles.js";
import { along, bounds, pointAt, project, shape, stations, through, tick, trace } from "./map-data.js";

const INK = { route: "#ffc53d", casing: "rgba(10, 12, 16, 0.75)", mine: "#3fb47f", other: "#ffffff", text: "#ffffff", halo: "rgba(12, 14, 18, 0.82)", muted: "#a6adb9", rail: "rgba(228, 232, 240, 0.62)", express: "rgba(150, 190, 255, 0.85)", road: "rgba(255, 170, 110, 0.55)", water: "#b9d8f2", peak: "#e3e6da" };
const FONT = '"Hiragino Sans", "Noto Sans JP", "Yu Gothic UI", "Meiryo", system-ui, sans-serif';
const KMH = (t) => `${Math.round(t.kmh)} km/h`;
export const km = (u) => `${(u / 1000).toFixed(1)} km`;
export const callName = (t) => t.service || t.def.name;

/** 画素の密度に合わせてキャンバスを用意し、画面の画素で描けるようにする */
function begin(canvas) {
  const r = Math.min(2, window.devicePixelRatio || 1), w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * r) || canvas.height !== Math.round(h * r)) {
    canvas.width = Math.round(w * r);
    canvas.height = Math.round(h * r);
  }
  const c = canvas.getContext("2d");
  c.setTransform(r, 0, 0, r, 0, 0);
  c.r = r;
  return { c, w, h };
}

// ---- 下地 -------------------------------------------------------------------

/** 架空の路線の下地: 地面の式から、起伏と土地利用の図を少しずつ描く */
class Relief {
  constructor(net) {
    const b = bounds(net), m = 2500, side = Math.max(m, ((b.z1 - b.z0 + 2 * m) * 2 - (b.x1 - b.x0)) / 2); // 横長の画面に合わせて広めに
    this.box = { x0: b.x0 - side, x1: b.x1 + side, z0: b.z0 - m, z1: b.z1 + m };
    const w = this.box.x1 - this.box.x0, h = this.box.z1 - this.box.z0;
    this.mpp = Math.max(w, h) / 560;
    this.w = Math.ceil(w / this.mpp);
    this.h = Math.ceil(h / this.mpp);
    this.canvas = document.createElement("canvas");
    this.canvas.width = this.w;
    this.canvas.height = this.h;
    this.row = 0;
    this.above = null;
  }

  covers(b) {
    return b.x0 >= this.box.x0 && b.x1 <= this.box.x1 && b.z0 >= this.box.z0 && b.z1 <= this.box.z1;
  }

  /** ms の間だけ描き進める。終わったら false */
  step(ms) {
    const end = performance.now() + ms, c = this.canvas.getContext("2d");
    const line = (j) => Float32Array.from({ length: this.w + 1 }, (_, i) => natural(this.box.x0 + (i + 0.5) * this.mpp, this.box.z0 + (j + 0.5) * this.mpp));
    while (this.row < this.h && performance.now() < end) {
      const j = this.row++, a = this.above || line(j), b = (this.above = line(j + 1)), im = c.createImageData(this.w, 1);
      for (let i = 0; i < this.w; i++) {
        const gx = ((a[i + 1] - a[i]) / this.mpp) * 2.2, gz = ((b[i] - a[i]) / this.mpp) * 2.2, n = Math.hypot(gx, gz, 1);
        const k = 0.42 + 0.92 * clamp((0.55 * gx + 0.55 * gz + 0.63) / n, 0, 1.2);
        const q = land(this.box.x0 + (i + 0.5) * this.mpp, this.box.z0 + (j + 0.5) * this.mpp), f = q.forest, g = (1 - f) * q.field;
        const mix = (x, y, z) => (x * f + y * g + z * (1 - f - g)) * k;
        im.data.set([mix(58, 118, 98), mix(84, 124, 112), mix(62, 92, 80), 255], i * 4);
      }
      c.putImageData(im, 0, j);
    }
    return this.row < this.h;
  }
}

/** 地図の下地と、線路以外のもの（実在の路線では routes/<id>/map.json） */
export class Backdrop {
  /** real: 実在の路線のデータ {map, photo, base}（架空の路線では null） */
  constructor(real) {
    this.real = real;
    this.images = []; // 粗い順
    this.lines = [];
    this.places = [];
    this.tunnels = [];
    this.ground = null;
    this.changed = 0; // 読み込みが進むと増える
    this.photos = new Map();
    this.levels = (real?.photo || []).map((L) => ({ size: L.size, has: new Set(L.tiles.map((t) => t.join("_"))) }));
  }

  async load() {
    if (!this.real?.map || this.job) return this.job;
    return (this.job = (async () => {
      const d = await this.real.map();
      this.places = d.places;
      this.tunnels = d.tunnels;
      this.ground = d.ground;
      this.lines = d.lines.map((l) => {
        const p = new Path2D(), pts = [];
        let x = l.p[0] * 10, z = l.p[1] * 10;
        p.moveTo(x, z);
        pts.push([x, z]);
        for (let i = 2; i < l.p.length; i += 2) {
          x += l.p[i] * 10;
          z += l.p[i + 1] * 10;
          p.lineTo(x, z);
          pts.push([x, z]);
        }
        return { t: l.t, n: l.n, path: p, pts };
      });
      this.changed++;
      const list = d.images.map(async (q) => {
        const im = new Image();
        im.src = `${this.real.base}${q.file}`;
        await im.decode();
        this.images = [...this.images, { im, ...q }].sort((a, b) => b.mpp - a.mpp);
        this.changed++;
      });
      await Promise.all(list);
    })().catch((e) => console.warn("地図の下地を読めません", e)));
  }

  /** 架空の路線の下地を作り進める */
  step(net, ms = 4) {
    if (this.real) return;
    if (!this.relief?.covers(bounds(net))) this.relief = new Relief(net);
    if (this.relief.row < this.relief.h) {
      this.relief.step(ms);
      this.changed++;
    }
  }

  _photo(size, name) {
    const k = `${size}/${name}`;
    let q = this.photos.get(k);
    if (q) {
      this.photos.delete(k); // 使った順に並べ直す
      this.photos.set(k, q);
      return q;
    }
    q = { im: new Image(), ok: false };
    q.im.src = `${this.real.base}photo/${k}.webp`;
    q.im.decode().then(() => {
      q.ok = true;
      this.changed++;
    }, () => {});
    this.photos.set(k, q);
    if (this.photos.size > 160) this.photos.delete(this.photos.keys().next().value);
    return q;
  }

  /** c は世界座標 (x, z) に合わせた描画面、view は見えている範囲 */
  draw(c, view) {
    const { box, mpp } = view;
    c.imageSmoothingEnabled = true;
    c.imageSmoothingQuality = "high";
    for (const q of this.images) c.drawImage(q.im, q.x, q.z, q.im.width * q.mpp, q.im.height * q.mpp);
    if (this.relief) c.drawImage(this.relief.canvas, this.relief.box.x0, this.relief.box.z0, this.relief.w * this.relief.mpp, this.relief.h * this.relief.mpp);
    // 近くを見るときは空中写真。粗い写真の上に細かい写真を重ねる
    const near = [...this.levels].sort((a, b) => b.size - a.size).filter((L) => mpp <= (L.size === 1024 ? 18 : 1.4));
    c.globalAlpha = 0.86;
    for (const L of near.slice(0, 2)) {
      for (let i = Math.floor(box.x0 / L.size); i * L.size < box.x1; i++) {
        for (let j = Math.floor(box.z0 / L.size); j * L.size < box.z1; j++) {
          if (!L.has.has(`${i}_${j}`)) continue;
          const q = this._photo(L.size, `${i}_${j}`);
          if (q.ok) c.drawImage(q.im, i * L.size, j * L.size, L.size + mpp * 0.6, L.size + mpp * 0.6);
        }
      }
    }
    c.globalAlpha = 1;
    c.lineJoin = c.lineCap = "round";
    for (const l of this.lines) {
      if (mpp > 220 && l.t === "rail" && l.pts.length < 4) continue;
      c.strokeStyle = INK[l.t];
      c.lineWidth = (l.t === "express" ? 1.8 : l.t === "road" ? 1.6 : 1.2) * mpp;
      c.stroke(l.path);
    }
  }
}

// ---- 線路と列車 -------------------------------------------------------------

/** 線路をまとめた描画用の線。線路が変わったら作り直す */
class Tracks {
  sync(net) {
    if (this.net === net && this.version === net.version) return this;
    this.net = net;
    this.version = net.version;
    this.open = new Path2D();
    this.tunnel = new Path2D();
    this.platforms = [];
    for (const e of net.edges.values()) {
      const q = shape(e);
      let i = 0;
      const run = (p, a, b) => {
        if (b <= a) return;
        p.moveTo(q.x[a], q.z[a]);
        for (let k = a + 1; k <= b; k++) p.lineTo(q.x[k], q.z[k]);
      };
      for (const [a, b] of q.tun) {
        run(this.open, i, a);
        run(this.tunnel, a, b);
        i = b;
      }
      run(this.open, i, q.s.length - 1);
    }
    const f = {};
    for (const st of net.stations.values()) {
      const e = net.edges.get(st.edge), p = new Path2D();
      for (let i = 0; i <= 8; i++) {
        e.path.at(clamp(st.s + st.len * (i / 8 - 0.5), 0, e.length), f);
        const x = f.x - Math.sin(f.th) * st.side * 4.2, z = f.z + Math.cos(f.th) * st.side * 4.2;
        i ? p.lineTo(x, z) : p.moveTo(x, z);
      }
      this.platforms.push(p);
    }
    this.stations = stations(net);
    return this;
  }
}
const tracks = new Tracks();

/** 見え方: 中心 (x, z)、1 画素の長さ mpp (m)、回転 rot */
class View {
  constructor(x = 0, z = 0, mpp = 10, rot = 0) {
    Object.assign(this, { x, z, mpp, rot, w: 1, h: 1 });
  }

  fit(w, h) {
    this.w = w;
    this.h = h;
    const r = (this.rot ? Math.hypot(w, h) : 0) / 2, a = Math.max(w / 2, r) * this.mpp, b = Math.max(h / 2, r) * this.mpp;
    this.box = { x0: this.x - a, x1: this.x + a, z0: this.z - b, z1: this.z + b };
    this.cos = Math.cos(this.rot);
    this.sin = Math.sin(this.rot);
    return this;
  }

  /** 世界 → 画面 */
  to(x, z) {
    const a = (x - this.x) / this.mpp, b = (z - this.z) / this.mpp;
    return [this.w / 2 + a * this.cos - b * this.sin, this.h / 2 + a * this.sin + b * this.cos];
  }

  /** 画面 → 世界 */
  from(px, py) {
    const a = (px - this.w / 2) * this.mpp, b = (py - this.h / 2) * this.mpp;
    return [this.x + a * this.cos + b * this.sin, this.z - a * this.sin + b * this.cos];
  }

  /** 描画面を世界座標に合わせる */
  apply(c) {
    const k = c.r / this.mpp;
    c.setTransform(k * this.cos, k * this.sin, -k * this.sin, k * this.cos, c.r * (this.w / 2 - (this.x * this.cos - this.z * this.sin) / this.mpp), c.r * (this.h / 2 - (this.x * this.sin + this.z * this.cos) / this.mpp));
  }
}

/** 重ならないように文字を置く */
class Labels {
  constructor(c, w, h) {
    Object.assign(this, { c, w, h, used: [] });
  }

  block(x, y, r) {
    this.used.push([x - r, y - r, x + r, y + r]);
  }

  /** 点 (x, y) の右・左・上・下の、空いている所に置く。lines: [{t, size, bold, color}]。置けたら true */
  put(x, y, lines, gap = 9, force = false) {
    const c = this.c, font = (l) => `${l.bold ? "700" : "400"} ${l.size}px ${FONT}`;
    let w = 0, h = 0;
    for (const l of lines) {
      c.font = font(l);
      l.w = c.measureText(l.t).width;
      w = Math.max(w, l.w);
      h += l.size * 1.25;
    }
    const at = gap ? [[x + gap, y - h / 2], [x - gap - w, y - h / 2], [x - w / 2, y - gap - h], [x - w / 2, y + gap]] : [[x - w / 2, y - h / 2]];
    const fits = ([a, b]) => a > 2 && b > 2 && a + w < this.w - 2 && b + h < this.h - 2 && !this.used.some(([p, q, r, s]) => a < r + 3 && a + w > p - 3 && b < s + 1 && b + h > q - 1);
    const p = at.find(fits) || (force ? at[0] : null);
    if (!p) return false;
    this.used.push([p[0], p[1], p[0] + w, p[1] + h]);
    c.textBaseline = "middle";
    c.lineJoin = "round";
    let yy = p[1];
    for (const l of lines) {
      c.font = font(l);
      c.textAlign = "left";
      const xx = gap ? (p === at[1] ? p[0] + w - l.w : p[0]) : p[0] + (w - l.w) / 2;
      c.strokeStyle = INK.halo;
      c.lineWidth = 3.5;
      c.strokeText(l.t, xx, yy + l.size * 0.62);
      c.fillStyle = l.color || INK.text;
      c.fillText(l.t, xx, yy + l.size * 0.62);
      yy += l.size * 1.25;
    }
    return true;
  }
}

function drawTracks(c, v, T) {
  const k = v.mpp, w = k > 25 ? 3 : k > 3 ? 2.6 : 2;
  v.apply(c);
  c.lineCap = "butt";
  c.lineJoin = "round";
  if (k < 5) {
    c.strokeStyle = "rgba(235, 235, 230, 0.7)";
    c.lineWidth = 5;
    for (const p of T.platforms) c.stroke(p);
  }
  c.strokeStyle = INK.casing;
  c.lineWidth = (w + 2.4) * k;
  c.stroke(T.open);
  c.lineWidth = (w + 1.4) * k;
  c.stroke(T.tunnel);
  c.strokeStyle = INK.route;
  c.lineWidth = w * k;
  c.stroke(T.open);
  c.setLineDash([5 * k, 4 * k]);
  c.stroke(T.tunnel);
  c.setLineDash([]);
}

/** 列車: 先頭の向きの矢印。近くでは編成の長さの帯も */
function drawTrain(c, v, t, mine, size = 7) {
  const f = {}, n = 6;
  if (v.mpp < 14) {
    v.apply(c);
    c.lineCap = "butt";
    for (const [col, w] of [[INK.casing, Math.max(7 * v.mpp, 4.6)], [mine ? INK.mine : INK.other, Math.max(4.4 * v.mpp, 3.2)]]) {
      c.beginPath();
      for (let i = 0; i <= n; i++) {
        t.route.frame(t.u + t.half * (2 * (i / n) - 1), f);
        i ? c.lineTo(f.x, f.z) : c.moveTo(f.x, f.z);
      }
      c.strokeStyle = col;
      c.lineWidth = w;
      c.stroke();
    }
  }
  t.route.frame(t.lead(), f);
  const [x, y] = v.to(f.x, f.z), a = f.th + (t.heading < 0 ? Math.PI : 0) + v.rot;
  c.setTransform(c.r * Math.cos(a), c.r * Math.sin(a), -c.r * Math.sin(a), c.r * Math.cos(a), c.r * x, c.r * y);
  c.beginPath();
  c.moveTo(size * 1.15, 0);
  c.lineTo(-size * 0.8, size * 0.85);
  c.lineTo(-size * 0.35, 0);
  c.lineTo(-size * 0.8, -size * 0.85);
  c.closePath();
  c.lineJoin = "round";
  c.lineWidth = 3;
  c.strokeStyle = INK.casing;
  c.stroke();
  c.fillStyle = mine ? INK.mine : INK.other;
  c.fill();
  if (mine) {
    c.lineWidth = 1.4;
    c.strokeStyle = "#fff";
    c.stroke();
  }
  c.setTransform(c.r, 0, 0, c.r, 0, 0);
  return [x, y];
}

function drawStation(c, x, y, r = 4.5) {
  c.beginPath();
  c.arc(x, y, r, 0, 7);
  c.fillStyle = "#fff";
  c.fill();
  c.lineWidth = 2;
  c.strokeStyle = "#14171c";
  c.stroke();
}

function scaleBar(c, v, x, y, most) {
  const L = tick(most * v.mpp, 1.0001) > most * v.mpp ? tick(most * v.mpp * 0.45, 1) : most * v.mpp, w = L / v.mpp;
  c.strokeStyle = INK.halo;
  c.lineWidth = 5;
  c.lineCap = "butt";
  const p = () => {
    c.beginPath();
    c.moveTo(x, y - 5);
    c.lineTo(x, y);
    c.lineTo(x + w, y);
    c.lineTo(x + w, y - 5);
    c.stroke();
  };
  p();
  c.strokeStyle = "#fff";
  c.lineWidth = 1.6;
  p();
  c.font = `400 11px ${FONT}`;
  c.textAlign = "left";
  c.textBaseline = "alphabetic";
  const t = L >= 1000 ? `${L / 1000} km` : `${L} m`;
  c.lineWidth = 3;
  c.strokeStyle = INK.halo;
  c.strokeText(t, x + w + 6, y + 1);
  c.fillStyle = "#fff";
  c.fillText(t, x + w + 6, y + 1);
}

/** 通しの経路と、その上の駅・地面の高さ。乗っている線路が変わったら作り直す */
export class Course {
  sync(net, edge, ground) {
    if (this.net === net && this.version === net.version && this.edge === edge && this.source === ground) return this;
    this.edge = edge;
    const chain = through(net, edge), key = chain.items.map((q) => q.edge.id).join();
    const same = this.net === net && this.version === net.version && this.key === key && this.source === ground;
    Object.assign(this, { net, edge, version: net.version, source: ground });
    if (same) return this;
    this.key = key;
    this.line = trace(chain);
    this.stops = along(this.line, stations(net));
    this.on = this.stops.filter((q) => q.u !== null);
    this.zero = this.line.loop ? 0 : this.on[0]?.u || 0; // 距離はいちばん端の駅から数える
    // 地面の高さ: 実在の路線は map.json の縦断、架空の路線は地面の式から
    const L = this.line, n = Math.max(2, Math.min(3000, Math.ceil(L.length / 100)));
    let grid = null;
    if (ground) {
      grid = new Map();
      for (let i = 0; i < ground.p.length; i += 3) grid.set(`${Math.floor(ground.p[i] / 100)}_${Math.floor(ground.p[i + 1] / 100)}`, ground.p[i + 2] / 10);
    }
    const look = (x, z) => {
      const a = Math.floor(x / 100), b = Math.floor(z / 100);
      for (let r = 0; r < 2; r++) for (let i = -r; i <= r; i++) for (let j = -r; j <= r; j++) {
        const h = grid.get(`${a + i}_${b + j}`);
        if (h !== undefined) return h;
      }
      return null;
    };
    this.land = Array.from({ length: n + 1 }, (_, i) => {
      const u = (L.length * i) / n, p = pointAt(L, u);
      return [u, grid ? look(p.x, p.z) : natural(p.x, p.z)];
    });
    return this;
  }

  /** 端の駅からの距離の表示 */
  km(u) {
    return km(u - this.zero);
  }

  /**
   * 列車 t の、経路の上の位置と向き {u, d: 離れ, dir: 経路の向きに進んでいれば 1}、これから通る駅 stops [{name, d: 停止位置までの距離, pass}]。
   * 駅の線路へ入る分岐がまだ開いていなくても数える
   */
  ahead(t) {
    const f = leadPoint(t), L = this.line, p = project(L, f.x, f.z);
    const a = pointAt(L, Math.max(0, p.u - 30)), b = pointAt(L, Math.min(L.length, p.u + 30));
    const dir = (Math.cos(f.th) * (b.x - a.x) + Math.sin(f.th) * (b.z - a.z)) * t.heading >= 0 ? 1 : -1;
    const stops = p.d > 150 ? [] : this.on.map((q) => {
      let d = (q.u - p.u) * dir;
      if (L.loop && d < -t.half) d += L.length;
      return { name: q.name, d: d + Math.min(t.half, q.list[0].len / 2), pass: !t.stopsAt(q.name) };
    }).filter((q) => q.d > 20).sort((x, y) => x.d - y.d);
    return { u: p.u, d: p.d, dir, stops };
  }

  /** u の前後の駅 [手前, 先] */
  between(u) {
    let a = null, b = null;
    for (const q of this.on) {
      if (q.u <= u) a = q;
      else if (!b) b = q;
    }
    return [a, b];
  }
}

const leadPoint = (t) => t.route.frame(t.lead(), {});

// ---- ミニマップ -------------------------------------------------------------

export const ZOOMS = [1, 2, 4, 8, 16, 32, 64, 128, 256];

export class MiniMap {
  /** canvas: 地図、strip: 路線の帯、caption: いまの区間の文字 */
  constructor(canvas, strip, caption, back, prefs) {
    Object.assign(this, { canvas, strip, caption, back, prefs });
    this.view = new View();
    this.course = new Course();
    this.at = 0;
  }

  zoom(d) {
    this.prefs.mapZoom = clamp((this.prefs.mapZoom ?? 3) + d, 0, ZOOMS.length - 1);
    this.at = 0;
  }

  /** 毎フレーム呼ぶ。focus: 列車を追わないときの中心（カメラの注視点） */
  frame(now, world, train, focus) {
    if (now - this.at < 70 || !this.canvas.clientWidth) return;
    this.at = now;
    this.back.step(world.net, 9);
    const T = tracks.sync(world.net), { c, w, h } = begin(this.canvas), v = this.view;
    const p = focus || !train ? { x: focus?.x ?? 0, z: focus?.z ?? 0 } : leadPoint(train);
    v.x = p.x;
    v.z = p.z;
    v.mpp = ZOOMS[clamp(this.prefs.mapZoom ?? 3, 0, ZOOMS.length - 1)];
    v.rot = this.prefs.mapUp && train && !focus ? -Math.PI / 2 - (p.th + (train.heading < 0 ? Math.PI : 0)) : 0;
    v.fit(w, h);
    c.fillStyle = "#2b332c";
    c.fillRect(0, 0, w, h);
    v.apply(c);
    this.back.draw(c, v);
    drawTracks(c, v, T);
    c.setTransform(c.r, 0, 0, c.r, 0, 0);
    const L = new Labels(c, w, h);
    L.used.push([0, 0, 34, 34], [0, h - 22, 96, h]); // 方位と縮尺の場所
    const inside = (q) => q[0] > -10 && q[1] > -10 && q[0] < w + 10 && q[1] < h + 10;
    for (const t of world.trains) {
      const f = leadPoint(t), q = v.to(f.x, f.z);
      if (t !== train && inside(q)) drawTrain(c, v, t, false, 6);
    }
    for (const s of T.stations) {
      const q = v.to(s.x, s.z);
      if (!inside(q)) continue;
      drawStation(c, ...q, 4);
      L.put(...q, [{ t: s.name, size: 12, bold: true }], 8);
    }
    if (train) drawTrain(c, v, train, true, 8);
    if (v.mpp <= 32) for (const s of this.back.places) {
      if (s.t !== "station" || T.stations.some((o) => o.name === s.n)) continue;
      const q = v.to(s.x, s.z);
      if (inside(q)) L.put(...q, [{ t: s.n, size: 10.5, color: "#d8dde6" }], 5);
    }
    // 方位: 北の向き
    const a = v.rot;
    c.setTransform(c.r * Math.cos(a), c.r * Math.sin(a), -c.r * Math.sin(a), c.r * Math.cos(a), c.r * 18, c.r * 18);
    c.beginPath();
    c.moveTo(0, -11);
    c.lineTo(5, 7);
    c.lineTo(0, 3.5);
    c.lineTo(-5, 7);
    c.closePath();
    c.fillStyle = "#fff";
    c.strokeStyle = INK.halo;
    c.lineWidth = 3;
    c.stroke();
    c.fill();
    c.setTransform(c.r, 0, 0, c.r, 0, 0);
    scaleBar(c, v, 8, h - 8, 60);
    this._strip(world, train);
  }

  /** 路線の帯: 端から端までの駅と列車 */
  _strip(world, train) {
    this.strip.parentElement.hidden = !train;
    if (!train) return;
    const C = this.course.sync(world.net, train.route.locate(train.lead()).edge, this.back.ground), { c, w, h } = begin(this.strip);
    c.clearRect(0, 0, w, h);
    const X = (u) => 8 + ((w - 16) * u) / C.line.length, y = h / 2;
    c.lineCap = "round";
    c.lineWidth = 3;
    c.strokeStyle = INK.route;
    c.beginPath();
    c.moveTo(X(0), y);
    c.lineTo(X(C.line.length), y);
    c.stroke();
    for (const q of C.on) drawStation(c, X(q.u), y, 3);
    const p = C.ahead(train), d = p.dir, x = X(p.u);
    c.beginPath();
    c.moveTo(x + 8 * d, y);
    c.lineTo(x - 5 * d, y + 6);
    c.lineTo(x - 5 * d, y - 6);
    c.closePath();
    c.strokeStyle = "#fff";
    c.lineWidth = 2;
    c.stroke();
    c.fillStyle = INK.mine;
    c.fill();
    const s = C.on.find((q) => Math.abs(q.u - p.u) < 260), [a, b] = C.between(p.u), text = s ? s.name : [a, b].filter(Boolean).map((q) => q.name)[d > 0 ? "slice" : "reverse"]().join(" → ") || "—";
    if (this.caption.textContent !== text) this.caption.textContent = text;
  }
}

// ---- 全体マップ -------------------------------------------------------------

export class Atlas {
  /**
   * el: {dialog, canvas, profile, tip, stops, trains, now}
   * act: {ride(列車), move(駅), message(文)}
   */
  constructor(el, back, act) {
    Object.assign(this, { el, back, act });
    this.view = new View();
    this.course = new Course();
    this.at = 0;
    this.hover = null; // 縦断面と地図で共通の、指している位置 u
    this.pointers = new Map();
    this._input();
  }

  get open() {
    return this.el.dialog.open;
  }

  show(world, train) {
    this.world = world;
    this.train = train;
    this.back.load();
    this.el.dialog.showModal();
    this.rows = null;
    if (!this.placed || this.placed !== world.net) {
      this.placed = world.net;
      this.whole();
    } else this.dirty = true;
    this.el.canvas.focus({ preventScroll: true });
  }

  close() {
    this.el.dialog.close();
  }

  /** 路線の全体が入るようにする */
  whole() {
    const { clientWidth: w, clientHeight: h } = this.el.canvas, b = bounds(this.world.net);
    this.view.x = (b.x0 + b.x1) / 2;
    this.view.z = (b.z0 + b.z1) / 2;
    this.view.mpp = Math.max((b.x1 - b.x0) / Math.max(80, w - 190), (b.z1 - b.z0) / Math.max(80, h - 70), 0.5);
    this.far = this.view.mpp * 1.6;
    this.dirty = true;
  }

  goto(p, mpp = this.view.mpp) {
    this.view.x = p.x;
    this.view.z = p.z;
    this.view.mpp = mpp;
    this.dirty = true;
  }

  zoom(k, px = this.view.w / 2, py = this.view.h / 2) {
    const [x, z] = this.view.from(px, py), v = this.view;
    v.mpp = clamp(v.mpp * k, 0.4, this.far || 1000);
    v.x = x - (px - v.w / 2) * v.mpp;
    v.z = z - (py - v.h / 2) * v.mpp;
    this.dirty = true;
  }

  _input() {
    const { canvas, profile } = this.el, at = (e) => {
      const r = e.target.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top];
    };
    let moved = 0;
    canvas.addEventListener("pointerdown", (e) => {
      canvas.setPointerCapture(e.pointerId);
      this.pointers.set(e.pointerId, at(e));
      if (this.pointers.size === 1) moved = 0;
    });
    canvas.addEventListener("pointermove", (e) => {
      const p = this.pointers.get(e.pointerId), q = at(e);
      if (!p) return this._point(q);
      if (this.pointers.size === 1) {
        this.view.x -= (q[0] - p[0]) * this.view.mpp;
        this.view.z -= (q[1] - p[1]) * this.view.mpp;
      } else {
        const o = [...this.pointers].find(([k]) => k !== e.pointerId)[1];
        this.zoom(Math.hypot(p[0] - o[0], p[1] - o[1]) / Math.max(20, Math.hypot(q[0] - o[0], q[1] - o[1])), (q[0] + o[0]) / 2, (q[1] + o[1]) / 2);
      }
      moved += Math.hypot(q[0] - p[0], q[1] - p[1]);
      this.pointers.set(e.pointerId, q);
      this.dirty = true;
    });
    const up = (e) => {
      const p = this.pointers.get(e.pointerId);
      this.pointers.delete(e.pointerId);
      if (!p || moved > 6 || e.type !== "pointerup") return;
      const hit = this._hit(p);
      if (hit?.train) this.act.ride(hit.train);
      else if (hit?.stop) this.goto(hit.stop, Math.min(this.view.mpp, 4));
    };
    canvas.addEventListener("pointerup", up);
    canvas.addEventListener("pointercancel", up);
    canvas.addEventListener("pointerleave", () => this._tip(null));
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      this.zoom(Math.exp(clamp(e.deltaY, -160, 160) * 0.0022), ...at(e));
    }, { passive: false });
    canvas.addEventListener("dblclick", (e) => this.zoom(0.4, ...at(e)));
    canvas.addEventListener("keydown", (e) => {
      const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], v = this.view;
      if (d) {
        v.x += d[0] * v.w * 0.15 * v.mpp;
        v.z += d[1] * v.h * 0.15 * v.mpp;
        this.dirty = true;
      } else if (e.key === "+" || e.key === ";") this.zoom(0.7);
      else if (e.key === "-") this.zoom(1 / 0.7);
      else if (e.key === "0") this.whole();
      else return;
      e.preventDefault();
    });
    const u = (e) => clamp((at(e)[0] - this.px0) / (this.px1 - this.px0), 0, 1) * this.course.line.length;
    profile.addEventListener("pointermove", (e) => {
      this.hover = u(e);
      this.dirty = true;
    });
    profile.addEventListener("pointerleave", () => {
      this.hover = null;
      this._tip(null);
      this.dirty = true;
    });
    profile.addEventListener("click", (e) => this.goto(pointAt(this.course.line, u(e)), Math.min(this.view.mpp, 40)));
  }

  _from() {
    return this.course.line.loop || !this.course.on[0] ? "起点から" : `${this.course.on[0].name}から`;
  }

  _hit([px, py]) {
    let best = null;
    for (const m of this.marks || []) {
      const d = Math.hypot(m.x - px, m.y - py) - (m.train ? 3 : 0);
      if (d < 14 && (!best || d < best.d)) best = { ...m, d };
    }
    return best;
  }

  _point(p) {
    const m = this._hit(p);
    this.el.canvas.style.cursor = m ? "pointer" : "";
    if (!m) return this._tip(null);
    if (m.train) return this._tip(p, `${callName(m.train)}　${m.train.def.name} ${m.train.units} 両\n${KMH(m.train)}${m.train === this.train ? "（乗っている列車）" : "　クリックで乗る"}`);
    this._tip(p, `${m.stop.name}\n${m.stop.u === null ? "" : `${this._from()} ${this.course.km(m.stop.u)}　`}標高 ${Math.round(m.stop.y)} m`);
  }

  _tip(p, text = "", from = this.el.canvas) {
    const t = this.el.tip;
    t.hidden = !p;
    if (!p) return;
    t.textContent = text;
    const r = from.getBoundingClientRect(), w = t.offsetWidth, h = t.offsetHeight;
    t.style.transform = `translate(${clamp(r.left + p[0] + 14, 4, innerWidth - w - 4)}px, ${clamp(r.top + p[1] - h - 10, 4, innerHeight - h - 4)}px)`;
  }

  /** 毎フレーム呼ぶ。動きがなければ 1 秒に 5 回だけ描く */
  frame(now, train) {
    if (this.train !== train) {
      this.train = train;
      this.dirty = true;
    }
    this.back.step(this.world.net, 8);
    if (this.seen !== this.back.changed) this.dirty = true;
    if (!this.dirty && now - this.at < 200) return;
    this.dirty = false;
    this.seen = this.back.changed;
    this.at = now;
    const net = this.world.net, e = train ? train.route.locate(train.lead()).edge : net.edges.values().next().value;
    if (e) this.course.sync(net, e, this.back.ground);
    this._map();
    if (e) this._profile();
    this._lists();
  }

  _map() {
    const { c, w, h } = begin(this.el.canvas), v = this.view.fit(w, h), T = tracks.sync(this.world.net), { back, train } = this;
    c.fillStyle = back.real ? "#1e2a26" : "#2b332c";
    c.fillRect(0, 0, w, h);
    v.apply(c);
    back.draw(c, v);
    drawTracks(c, v, T);
    c.setTransform(c.r, 0, 0, c.r, 0, 0);
    this.marks = [];
    const L = new Labels(c, w, h), inside = ([x, y], m = 0) => x > -m && y > -m && x < w + m && y < h + m;
    L.used.push([0, h - 26, 130, h]);
    const seen = new Map((this.course.stops || []).map((q) => [q.list[0], q]));
    // 重なりを避ける順: 乗っている列車 → 路線の駅 → 列車 → トンネル → 山・川 → 在来線の駅と路線名
    const S = T.stations.map((s) => ({ s, q: seen.get(s.list[0]) || { ...s, u: null }, p: v.to(s.x, s.z) })).filter((o) => inside(o.p, 10));
    for (const o of S) {
      drawStation(c, ...o.p, 5);
      L.block(...o.p, 5);
      this.marks.push({ x: o.p[0], y: o.p[1], stop: o.q });
    }
    const M = [...this.world.trains].sort((a, b) => (a === train) - (b === train)).map((t) => {
      const f = leadPoint(t), p = v.to(f.x, f.z);
      if (!inside(p, 10)) return null;
      drawTrain(c, v, t, t === train, t === train ? 9 : 7);
      this.marks.push({ x: p[0], y: p[1], train: t });
      return { t, p };
    }).filter(Boolean).reverse();
    for (const o of S) L.put(...o.p, [{ t: o.s.name, size: 14, bold: true }, ...(o.q.u === null || o.q.u === undefined ? [] : [{ t: this.course.km(o.q.u), size: 11, color: "#d5dae3" }])], 10);
    for (const { t, p } of M) L.put(...p, [{ t: `${callName(t)}　${KMH(t)}`, size: 11, bold: t === train, color: t === train ? "#9ff0c8" : "#ffffff" }], 11);
    if (v.mpp < 260) for (const t of back.tunnels) {
      const a = v.to(...t.a), b = v.to(...t.b);
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 46) L.put((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, [{ t: t.n, size: 11, color: "#ffe2a0" }, { t: `${t.l.toLocaleString()} m`, size: 10, color: "#e6d6ac" }], 10);
    }
    for (const q of back.places) {
      if (q.t === "station") continue;
      const p = v.to(q.x, q.z);
      if (!inside(p)) continue;
      if (q.t === "peak") {
        if (!L.put(...p, [{ t: `${q.n} ${q.h} m`, size: 11, color: INK.peak }], 8)) continue;
        c.beginPath();
        c.moveTo(p[0], p[1] - 5);
        c.lineTo(p[0] + 5, p[1] + 4);
        c.lineTo(p[0] - 5, p[1] + 4);
        c.closePath();
        c.fillStyle = INK.peak;
        c.strokeStyle = INK.halo;
        c.lineWidth = 2.5;
        c.stroke();
        c.fill();
      } else L.put(...p, [{ t: q.n, size: 12, color: INK.water }], 0);
    }
    if (v.mpp < 60) for (const q of back.places) {
      if (q.t !== "station" || S.some((o) => o.s.name === q.n)) continue;
      const p = v.to(q.x, q.z);
      if (!inside(p)) continue;
      c.fillStyle = "#e8ebf0";
      c.strokeStyle = INK.halo;
      c.lineWidth = 2;
      c.beginPath();
      c.arc(...p, 2.6, 0, 7);
      c.stroke();
      c.fill();
      L.put(...p, [{ t: q.n, size: 11, color: "#dfe3ea" }], 6);
    }
    // 路線・道路の名前: 見えている頂点のうち、画面の中ほどに近い所へ
    if (v.mpp < 220) {
      const best = new Map();
      for (const l of back.lines) if (l.n) for (const q of l.pts) {
        const p = v.to(...q);
        if (!inside(p, -40)) continue;
        const d = Math.hypot(p[0] - w * 0.55, p[1] - h * 0.45);
        if (d < (best.get(l.n)?.d ?? Infinity)) best.set(l.n, { d, p, l });
      }
      for (const [n, q] of best) L.put(...q.p, [{ t: n, size: 10.5, color: q.l.t === "road" ? "#ffd3b0" : q.l.t === "express" ? "#c9dcff" : "#d8dde6" }], 7);
    }
    if (this.hover !== null && this.course.line) {
      const p = v.to(...((q) => [q.x, q.z])(pointAt(this.course.line, this.hover)));
      c.beginPath();
      c.arc(...p, 8, 0, 7);
      c.strokeStyle = "#fff";
      c.lineWidth = 2.5;
      c.stroke();
    }
    scaleBar(c, v, 14, h - 12, 100);
  }

  /** 縦断面: 地面・線路・トンネル・駅・列車。横は起点からの距離、縦は標高 */
  _profile() {
    const { c, w, h } = begin(this.el.profile), C = this.course, P = C.line;
    c.clearRect(0, 0, w, h);
    const x0 = (this.px0 = 46), x1 = (this.px1 = w - 14), y0 = h - 20, y1 = 24;
    const ys = P.y, land = C.land.filter((q) => q[1] !== null);
    let lo = Math.min(...ys), hi = Math.max(...ys);
    lo = land.reduce((a, q) => Math.min(a, q[1]), lo);
    const top = land.reduce((a, q) => Math.max(a, q[1]), hi), step = tick(Math.max(20, top - lo), 4);
    lo = Math.floor(lo / step + 0.12) * step; // わずかに 0 m を下回るだけなら、0 m を下の端にする
    hi = Math.max(top, lo + step);
    const X = (u) => x0 + ((x1 - x0) * u) / P.length, Y = (v) => y0 - ((y0 - y1) * (Math.max(v, lo) - lo)) / (hi - lo);
    c.font = `400 11px ${FONT}`;
    c.lineWidth = 1;
    c.textBaseline = "middle";
    for (let v = lo; v <= hi; v += step) {
      c.strokeStyle = "rgba(255, 255, 255, 0.09)";
      c.beginPath();
      c.moveTo(x0, Y(v));
      c.lineTo(x1, Y(v));
      c.stroke();
      c.fillStyle = INK.muted;
      c.textAlign = "right";
      c.fillText(`${v}`, x0 - 7, Y(v));
    }
    c.textAlign = "left";
    c.fillText("標高 m", 4, 10);
    if (land.length) {
      c.beginPath();
      c.moveTo(X(land[0][0]), y0);
      for (const [u, g] of land) c.lineTo(X(u), Y(g));
      c.lineTo(X(land[land.length - 1][0]), y0);
      c.closePath();
      c.fillStyle = "#3c4a41";
      c.fill();
    }
    // いま地図に映っている範囲
    const [a, b] = this._visible();
    if (b > a && b - a < P.length * 0.98) {
      c.fillStyle = "rgba(255, 255, 255, 0.08)";
      c.fillRect(X(a), y1 - 6, Math.max(3, X(b) - X(a)), y0 - y1 + 6);
    }
    const run = (u0, u1) => {
      c.beginPath();
      const p = pointAt(P, u0);
      c.moveTo(X(u0), Y(p.y));
      P.u.forEach((u, i) => u > u0 && u < u1 && c.lineTo(X(u), Y(P.y[i])));
      c.lineTo(X(u1), Y(pointAt(P, u1).y));
      c.stroke();
    };
    c.lineCap = "butt";
    c.lineJoin = "round";
    c.strokeStyle = INK.route;
    c.lineWidth = 2.4;
    let u = 0;
    for (const [s, e] of P.tun) {
      if (s > u) run(u, s);
      u = e;
    }
    if (u < P.length) run(u, P.length);
    c.setLineDash([4, 3]);
    for (const [s, e] of P.tun) run(s, e);
    c.setLineDash([]);
    let last = -Infinity;
    for (const q of C.on) {
      const x = X(q.u), p = pointAt(P, q.u);
      c.strokeStyle = "rgba(255, 255, 255, 0.3)";
      c.lineWidth = 1;
      c.beginPath();
      c.moveTo(x, y1 - 4);
      c.lineTo(x, y0);
      c.stroke();
      drawStation(c, x, Y(p.y), 3.2);
      c.font = `600 11px ${FONT}`;
      const tw = c.measureText(q.name).width, tx = clamp(x - tw / 2, x0, x1 - tw);
      if (tx > last + 6) {
        c.fillStyle = INK.text;
        c.textAlign = "left";
        c.fillText(q.name, tx, 12);
        last = tx + tw;
      }
    }
    c.font = `400 11px ${FONT}`;
    c.fillStyle = INK.muted;
    c.textAlign = "center";
    const g = tick(P.length / 1000, Math.max(2, Math.floor((x1 - x0) / 90)));
    for (let k = 0, x; (x = X(C.zero + k * 1000)) < x1 - 8; k += g) c.fillText(k === 0 ? "0 km" : `${k}`, x, h - 8);
    for (const t of [...this.world.trains].sort((p, q) => (p === this.train) - (q === this.train))) {
      const f = leadPoint(t), p = project(P, f.x, f.z);
      if (p.d > 90) continue;
      const x = X(p.u), y = Y(f.y);
      c.beginPath();
      c.arc(x, y, t === this.train ? 5.5 : 4, 0, 7);
      c.fillStyle = t === this.train ? INK.mine : INK.other;
      c.fill();
      c.lineWidth = 2;
      c.strokeStyle = t === this.train ? "#fff" : "#14171c";
      c.stroke();
    }
    if (this.hover !== null) {
      const x = X(this.hover), p = pointAt(P, this.hover), l = land.reduce((m, q) => (Math.abs(q[0] - this.hover) < Math.abs(m[0] - this.hover) ? q : m), land[0] || [0, null]);
      c.strokeStyle = "rgba(255, 255, 255, 0.7)";
      c.lineWidth = 1;
      c.beginPath();
      c.moveTo(x, y1 - 4);
      c.lineTo(x, y0);
      c.stroke();
      const q = pointAt(P, Math.min(P.length, this.hover + 40)), o = pointAt(P, Math.max(0, this.hover - 40)), gr = (q.y - o.y) / Math.max(1, Math.hypot(q.x - o.x, q.z - o.z)) * 1000;
      const tun = P.tun.some(([s, e]) => this.hover >= s && this.hover <= e);
      this._tip([x, Y(p.y)], `${this._from()} ${this.course.km(this.hover)}\n線路 ${p.y.toFixed(1)} m　${Math.abs(gr) < 0.3 ? "平坦" : `${gr > 0 ? "上り" : "下り"} ${Math.abs(gr).toFixed(0)}‰`}\n${tun ? "トンネル　" : ""}地面 ${l[1] === null ? "—" : Math.round(l[1])} m`, this.el.profile);
    }
  }

  /** 地図に映っている、経路の範囲 [u0, u1] */
  _visible() {
    const P = this.course.line, b = this.view.box;
    let a = Infinity, z = -Infinity;
    P.u.forEach((u, i) => {
      if (P.x[i] < b.x0 || P.x[i] > b.x1 || P.z[i] < b.z0 || P.z[i] > b.z1) return;
      a = Math.min(a, u);
      z = Math.max(z, u);
    });
    return [a, z];
  }

  _lists() {
    // 乗っている列車の入れる線路がある駅だけを並べる
    const { el, world, train } = this, kinds = (q) => q.list.map((s) => world.net.edges.get(s.edge)?.kind).filter(Boolean);
    const stops = (this.course.stops || []).filter((q) => !train || kinds(q).some((k) => fits(train.def, k)));
    const key = `${this.course.key}|${stops.map((q) => q.name)}|${world.trains.map((t) => t.id)}|${train?.id}`;
    if (this.rows?.key !== key) {
      const row = (tag, cls, ...cells) => {
        const r = document.createElement(tag);
        r.className = cls;
        r.append(...cells);
        return r;
      };
      const span = (cls, text = "") => {
        const s = document.createElement("span");
        s.className = cls;
        s.textContent = text;
        return s;
      };
      const button = (cls, text, title, go) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = cls;
        if (typeof text === "string") b.textContent = text;
        else b.append(...text);
        if (title) b.title = title;
        b.addEventListener("click", go);
        return b;
      };
      this.rows = { key, trains: [] };
      el.stops.replaceChildren(...stops.map((q) => row("li", "", button("stop", [span("name", q.name), span("num", q.u === null ? "ほかの線" : this.course.km(q.u)), span("num", `${Math.round(q.y)} m`)], `${q.name}を地図の中央に`, () => this.goto(q, Math.min(this.view.mpp, 4))),
        button("go", "移動", train ? `乗っている列車を${q.name}のホームへ移します` : "", () => this.act.move(q)))));
      if (!train) el.stops.querySelectorAll(".go").forEach((b) => (b.disabled = true));
      el.trains.replaceChildren(...world.trains.map((t) => {
        const speed = span("num"), next = span("next");
        this.rows.trains.push({ t, speed, next });
        const b = button("ride", [span("name", `${callName(t)}`), speed, next], `${t.def.name}（${t.variantName}）${t.units} 両に乗る`, () => this.act.ride(t));
        b.setAttribute("aria-pressed", String(t === train));
        return row("li", "", b);
      }));
    }
    for (const r of this.rows.trains) {
      r.speed.textContent = KMH(r.t);
      const at = r.t.doors && world.net.stations.get(r.t.skip?.split(":")[0]), n = r.t.next || r.t.view?.stations?.find((q) => !q.pass && q.visit !== r.t.skip);
      const next = at ? null : n?.st.name || (this.course.line ? this.course.ahead(r.t).stops.find((q) => !q.pass)?.name : null);
      r.next.textContent = at ? `${at.name}に停車中` : next ? `次は ${next}` : "";
    }
  }
}
