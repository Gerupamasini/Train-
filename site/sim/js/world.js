// 描画と走行をまとめる「世界」
import * as THREE from "three";
import { Network } from "./network.js";
import { Train } from "./train.js";
import { overlap, relocate } from "./relocate.js";
import { VEHICLES, fits } from "./vehicles.js";
import { Ground, realTerrain } from "./ground.js";
import { loadKit, loadGLTF } from "./kit.js";
import { TrackView } from "./track-view.js";
import { LandView } from "./land-view.js";
import { TrainView } from "./car-view.js";
import { Sun, loadSky } from "./sky.js";
import { TunnelLight } from "./lamps.js";
import { Scenery } from "./scenery.js";
import { Signals } from "./signals.js";
import { City } from "./city.js";

export const QUALITY = {
  low: { name: "低", ratio: 1, shadow: 1024, tree: 700, near: 45, track: 0.6, grass: false, cars: 0 },
  mid: { name: "中", ratio: 1.5, shadow: 2048, tree: 1300, near: 90, track: 1, grass: true, cars: 45 },
  high: { name: "高", ratio: 2, shadow: 4096, tree: 1900, near: 130, track: 1.4, grass: true, cars: 110 },
};

/** 近い 2 乗平均の明るさがそろうよう、画像を読み込む */
const texture = (url, srgb) => new THREE.TextureLoader().loadAsync(url).then((t) => {
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
});

export class World {
  constructor(canvas) {
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, reversedDepthBuffer: true, powerPreference: "high-performance" }));
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 0.82;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(55, 1, 0.1, 16000);
    this.scene.add(this.camera);
    this.ground = new Ground();
    this.net = new Network();
    this.trains = [];
    this.views = new Map();
    this.speed = 1;
    this.time = 0;
    this.quality = "mid";
    this.inside = null; // {train, car, seat}: 車内のカメラ。seat = 客室
    this.signals = new Signals((node) => this.tracks?.switched(node));
  }

  /** 素材を読む。catalog は models.json、real は実在の路線の景色（routes.js の land。架空の路線では null） */
  async load(catalog, base, onProgress, real = null) {
    this.catalog = catalog;
    this.base = base;
    const url = (id, key) => {
      const v = catalog.models.find((m) => m.id === id)?.variants.find((q) => q.key === key);
      if (!v?.full) throw new Error(`部品 ${id} / ${key} が models.json にありません`);
      return { full: base + v.full.url, lite: v.lite ? base + v.lite.url : null };
    };
    let done = 0;
    const total = real ? 17 : 16;
    const tick = (p) => p.then((x) => (onProgress(++done / total), x));
    const kit = (id, key) => tick(loadKit(url(id, key)));
    const tree = async (key) => {
      const u = url("tree", key);
      const pick = (g) => {
        const l = [];
        g.scene.updateMatrixWorld(true);
        g.scene.traverse((o) => o.isMesh && l.push({ geometry: o.geometry, mat: o.material }));
        return l;
      };
      const [a, b] = await Promise.all([loadGLTF(u.full), loadGLTF(u.lite)]);
      return { full: pick(a), far: pick(b) };
    };
    const A = new URL("../assets/", import.meta.url).href;
    const [sky, narrow, standard, slab, turnout, viaduct, catenary, station, tunnel, misc, sugi, broad, grassT, g, n, f, s] = await Promise.all([
      loadSky(this.renderer, this.scene, base + catalog.environment),
      kit("track", "narrow"), kit("track", "standard"), kit("track", "slab"), kit("track", "turnout"),
      kit("wayside", "viaduct"), kit("wayside", "catenary"), kit("wayside", "station"), kit("wayside", "tunnel"), kit("wayside", "misc"),
      tick(tree("sugi")), tick(tree("broadleaf")), tick(tree("grass")),
      tick(texture(`${A}grass.jpg`, true)), texture(`${A}grass_normal.jpg`, false), tick(texture(`${A}forest.jpg`, true)), tick(texture(`${A}soil.jpg`, true)),
    ]);
    const building = real && await kit("building", "town");
    this.sun = new Sun(this.scene, sky.sun);
    this.tunnel = new TunnelLight(this.scene, this.ground);
    this.scene.fog = new THREE.FogExp2(sky.haze, 0.00012);
    const max = this.renderer.capabilities.getMaxAnisotropy();
    const kits = { narrow, standard, slab, turnout, viaduct, catenary, station, tunnel, misc };
    for (const k of Object.values(kits)) for (const m of k.materials.values()) if (m.map) m.map.anisotropy = m.map === null ? 1 : Math.min(8, max);
    this.tracks = new TrackView(this.scene, kits, this.ground);
    this.land = new LandView(this.scene, this.ground, { textures: { grass: g, normal: n, forest: f, soil: s }, trees: [{ ...sugi, tint: [2.3, 2.4, 1.9] }, { ...broad, tint: [1.7, 1.7, 1.5] }], grass: grassT.full, real });
    if (real) {
      this.scenery = new Scenery(this.scene, real.scenery, url);
      this.tracks.gantries = real.gantries;
      this.tracks.ready = (x, z) => realTerrain().ready(x, z);
      this.city = new City(this.scene, building, real.city, real.readCity, this.ground, this.tracks.ready);
    }
    this.setQuality(this.quality);
  }

  setQuality(q) {
    const Q = QUALITY[q] || QUALITY.mid;
    this.quality = QUALITY[q] ? q : "mid";
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, Q.ratio));
    if (this.sun) {
      const s = this.sun.light.shadow;
      if (s.mapSize.x !== Q.shadow) {
        s.mapSize.set(Q.shadow, Q.shadow);
        s.map?.dispose();
        s.map = null;
      }
    }
    if (this.land) {
      this.land.trees.near = Q.near;
      this.land.trees.far = Q.tree;
      this.land.trees.grassOn = Q.grass;
      this.land.trees.last.x = 1e9;
      this.tracks.scale = Q.track;
      if (this.scenery) this.scenery.scale = Q.track;
      if (this.city) this.city.scale = Q.track;
    }
    this.resize();
  }

  resize() {
    const c = this.renderer.domElement, w = c.clientWidth || 1, h = c.clientHeight || 1;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // ---- 路線と列車 ----

  setNetwork(net) {
    for (const t of [...this.trains]) this.removeTrain(t);
    this.net = net;
    this.signals.clear();
    net.onSplit = (q) => this.trains.forEach((t) => t.route.replace(q));
    this.changed(null);
  }

  /** 線路を変えたあとに呼ぶ。box: 変わった範囲（null なら全部） */
  changed(box) {
    this.ground.rebuild(this.net);
    this.tracks?.sync(this.net);
    const M = 60;
    this.land?.dirty(box ? { x0: box.x0 - M, x1: box.x1 + M, z0: box.z0 - M, z1: box.z1 + M } : { x0: -1e9, x1: 1e9, z0: -1e9, z1: 1e9 });
  }

  /** 列車を置く。置けなければ理由の文字列を返す */
  addTrain(d) {
    const def = VEHICLES[d.model], edge = this.net.edges.get(d.edge);
    if (!def || !edge) return "線路の上に置いてください";
    if (!fits(def, edge.kind)) return `${def.name}は${def.gauge === "narrow" ? "在来線（狭軌）" : "新幹線（標準軌）"}の線路にだけ置けます`;
    const units = def.units.includes(d.units) ? d.units : def.defaultUnits;
    const t = new Train(this.net, def, { model: d.model, variant: d.variant, units, edge, s: d.s, dir: d.dir || 1, shuttle: Boolean(d.shuttle), service: d.service, pass: d.pass });
    t.signals = this.signals;
    if (!t.fitsTrack()) return "線路の長さが足りません";
    if (this.trains.some((o) => t.route.items.some((q) => overlap(t.occupied(q.edge), o.occupied(q.edge))))) return "ほかの列車と重なります";
    t.cab = d.cab || 1;
    t.auto = Boolean(d.auto);
    if (t.auto) t.setBrake(0);
    const v = this.variantsOf(d.model);
    const p = v.find((q) => q.key === d.variant) || v[0];
    if (!p) return "車両のモデルが見つかりません";
    t.variantName = p.name;
    t.variant = p.key;
    this.trains.push(t);
    const w = this._view(t, p);
    w.ready.catch((e) => {
      console.error(e);
      this.onError?.(e);
    });
    this.views.set(t, w);
    return t;
  }

  /** 形式ごとの塗装の一覧。両数だけが違うモデル（layout つき）は除く */
  variantsOf(model) {
    return (this.catalog.models.find((m) => m.id === model)?.variants || []).filter((v) => !v.layout);
  }

  /** 塗装 p・両数 units の表示。両数ごとに別の GLB がある形式では、その両数のものを使う */
  _view(t, p, units = t.units) {
    const key = t.def.files?.[units];
    if (key) p = this.catalog.models.find((m) => m.id === t.model).variants.find((v) => v.key === p.key + key);
    if (!p) throw new Error(`${t.def.name} ${units} 両のモデルが models.json にありません`);
    return new TrainView(this.scene, t, { full: this.base + p.full.url, lite: this.base + (p.lite || p.full).url }, units);
  }

  /** 両数を替えたときの編成の中心。ほかの列車や行き止まりで置けなければ null */
  _placeFor(t, units) {
    const others = this.trains.filter((o) => o !== t);
    return t.placeFor(units, (u, half) => !others.some((o) => t.route.items.some((q) => overlap(t.occupied(q.edge, u, half), o.occupied(q.edge)))));
  }

  /**
   * 列車の塗装と両数を替える。新しいモデルを読み終えてから入れ替えるので、走行中でも列車は消えない。
   * 読んでいる間は t.want に替える先が入る。替えたら true、途中で別の指定に替わったら false、置けないときは理由の文字列を返す
   */
  async change(t, d) {
    const now = { variant: t.variant, units: t.units }, want = { ...(t.want || now), ...d };
    t.want = null; // 読んでいる途中のものは取りやめる
    const p = this.variantsOf(t.model).find((q) => q.key === want.variant);
    if (!p || (want.variant === now.variant && want.units === now.units)) return false;
    const resize = want.units !== now.units;
    const blocked = `${want.units} 両にする場所がありません。前後の空いた線路で替えてください`;
    if (resize && this._placeFor(t, want.units) === null) return blocked;
    const w = this._view(t, p, want.units);
    t.want = want;
    const current = () => t.want === want && this.views.has(t);
    try {
      await w.ready;
      if (current() && this.views.get(t).models[0]) await w.loadFull();
    } catch (e) {
      w.dispose();
      if (!current()) return false;
      t.want = null;
      throw e;
    }
    if (!current()) {
      w.dispose();
      return false;
    }
    t.want = null;
    if (resize) {
      const u = this._placeFor(t, want.units); // 読んでいる間に動いているので、もう一度調べる
      if (u === null) {
        w.dispose();
        return blocked;
      }
      t.setUnits(want.units, u);
    }
    t.variant = p.key;
    t.variantName = p.name;
    const old = this.views.get(t);
    this.views.set(t, w);
    this._show(t, w); // 車両の位置を先に決める（車内のカメラが飛ばないように）
    old.dispose();
    return true;
  }

  /** 列車 t を駅 name のホームへ移す（relocate.js） */
  moveTo(t, name, near = null) {
    return relocate(this.net, this.trains, this.signals, t, name, near);
  }

  removeTrain(t) {
    this.views.get(t)?.dispose();
    this.views.delete(t);
    this.trains = this.trains.filter((q) => q !== t);
  }

  /** 線路 e の上にいる列車 */
  trainOn(e, s0 = -1, s1 = Infinity) {
    return this.trains.find((t) => t.occupied(e).some(([a, b]) => b > s0 && a < s1));
  }

  /** 分岐器を切り替える。列車がまたがっていれば切り替えない */
  throwSwitch(node, side) {
    for (const e of this.net.at(node, side)) {
      const end = e.a === node.id && e.aSide === side ? 0 : e.length;
      const near = end ? [e.length - 40, e.length + 1] : [-1, 40];
      if (this.trainOn(e, ...near)) return false;
    }
    this.net.throwSwitch(node, side);
    node.hand = this.time + 180; // 自動の進路に、すぐには戻させない
    // 切り替えた先を覚えている経路は、列車の後ろだけにする
    for (const t of this.trains) t.route.trim(t.u - t.half, t.u + t.half);
    this.tracks.switched(node);
    return true;
  }

  // ---- 毎フレーム ----

  step(dt) {
    dt = Math.min(dt, 0.1) * this.speed;
    const n = Math.max(1, Math.ceil(dt / (1 / 40)));
    this.signals.now = this.time;
    for (let i = 0; i < n; i++) {
      for (const t of this.trains) t.step(dt / n, this.trains);
      this.signals.step(this.trains);
    }
    this.time += dt;
  }

  _show(t, v) {
    const inside = this.inside?.train === t, cars = QUALITY[this.quality].cars;
    v.detail = cars;
    v.update(this.camera.position, this.time, { inside: inside ? this.inside.car : -1, full: cars > 0 || inside });
  }

  /** 描画の準備。focus: 影の中心、size: 影の範囲、speed: カメラの速さ (m/s) */
  prepare(focus, size, speed, budget = 6) {
    const cam = this.camera.position;
    for (const [t, v] of this.views) {
      v.dark = this.tunnel.dark;
      this._show(t, v);
    }
    this.tunnel.update(cam, this.views.values(), Boolean(this.inside?.seat));
    const wait = this._stream(cam, focus);
    const a = this.tracks.update(cam, budget);
    const b = this.land.update(cam, budget, speed);
    const c = (this.scenery ? this.scenery.update(cam) : 0) + (this.city ? this.city.update(cam) : 0);
    this.sun.follow(focus, size);
    this.loading = wait > 0;
    return a || b > 2 || c > 0 || wait > 0;
  }

  /** 実在の路線の地形を、カメラと注視点のまわりだけ順に読む。まだそろっていない近くのシートの数を返す */
  _stream(cam, focus) {
    const T = realTerrain();
    if (!T) return 0;
    const at = [{ x: cam.x, z: cam.z, far: 13000, near: 4200 }];
    if (Math.hypot(focus.x - cam.x, focus.z - cam.z) < 5000) at.push({ x: focus.x, z: focus.z, far: 9000, near: 3000 });
    const wait = T.want(at);
    for (const b of T.changed.splice(0)) this.land.dirty({ x0: b.x0 - 64, x1: b.x1 + 64, z0: b.z0 - 64, z1: b.z1 + 64 });
    return wait;
  }

  render() {
    this.renderer.render(this.scene, this.camera);
  }
}
