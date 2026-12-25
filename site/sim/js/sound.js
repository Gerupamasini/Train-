// 音（すべて WebAudio でその場で合成する）
import { KINDS } from "./network.js";
import { structureAt } from "./ground.js";

export class Sound {
  constructor() {
    this.on = false;
    this.volume = 0.7;
  }

  start() {
    if (this.ctx) {
      this.ctx.resume();
      this.on = true;
      return;
    }
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const c = (this.ctx = new C());
    const master = (this.master = c.createGain());
    master.gain.value = 0;
    const comp = c.createDynamicsCompressor();
    master.connect(comp).connect(c.destination);
    const n = c.sampleRate * 3, buf = (this.noise = c.createBuffer(1, n, c.sampleRate)), d = buf.getChannelData(0);
    let b = 0;
    for (let i = 0; i < n; i++) {
      const w = Math.random() * 2 - 1;
      b = b * 0.96 + w * 0.04; // 低い成分を多めにした雑音
      d[i] = b * 5 + w * 0.18;
    }
    const noise = (type, f, q) => {
      const s = c.createBufferSource(), k = c.createBiquadFilter(), g = c.createGain();
      s.buffer = buf;
      s.loop = true;
      k.type = type;
      k.frequency.value = f;
      k.Q.value = q;
      g.gain.value = 0;
      s.connect(k).connect(g).connect(master);
      s.start(0, Math.random() * 2);
      return { k, g };
    };
    this.roll = noise("lowpass", 200, 0.4);
    this.wind = noise("bandpass", 900, 0.5);
    this.squeal = noise("bandpass", 2600, 14);
    this.idle = noise("lowpass", 260, 0.7);
    const osc = (type) => {
      const o = c.createOscillator(), g = c.createGain();
      o.type = type;
      o.frequency.value = 60;
      g.gain.value = 0;
      o.connect(g);
      o.start();
      return { o, g };
    };
    this.engLp = c.createBiquadFilter();
    this.engLp.type = "lowpass";
    this.engLp.connect(master);
    this.eng = [osc("sawtooth"), osc("sawtooth"), osc("square")];
    this.eng.forEach((e) => e.g.connect(this.engLp));
    this.inv = [osc("triangle"), osc("sine"), osc("sine")];
    this.inv.forEach((e) => e.g.connect(master));
    this.on = true;
  }

  stop() {
    this.on = false;
    if (this.ctx) this.master.gain.setTargetAtTime(0, this.ctx.currentTime, 0.05);
  }

  _burst(freq, gain, len, when = 0, q = 1.2) {
    const c = this.ctx, t = c.currentTime + when;
    const s = c.createBufferSource(), k = c.createBiquadFilter(), g = c.createGain();
    s.buffer = this.noise;
    k.type = "bandpass";
    k.frequency.value = freq;
    k.Q.value = q;
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.0008, t + len);
    s.connect(k).connect(g).connect(this.master);
    s.start(t, Math.random() * 2, len + 0.05);
  }

  horn(def) {
    if (!this.on || !this.ctx) return;
    const c = this.ctx, t = c.currentTime;
    for (const f of def.sound === "diesel" ? [311, 370] : [440, 554, 659]) {
      const o = c.createOscillator(), g = c.createGain(), k = c.createBiquadFilter();
      o.type = "sawtooth";
      o.frequency.value = f;
      k.type = "lowpass";
      k.frequency.value = 1900;
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(0.14, t + 0.06);
      g.gain.setValueAtTime(0.14, t + 0.9);
      g.gain.linearRampToValueAtTime(0, t + 1.15);
      o.connect(k).connect(g).connect(this.master);
      o.start(t);
      o.stop(t + 1.2);
    }
  }

  air() {
    if (this.on && this.ctx) this._burst(3200, 0.35, 0.8, 0, 0.6);
  }

  chime() {
    if (!this.on || !this.ctx) return;
    const c = this.ctx;
    [880, 698, 880, 698].forEach((f, i) => {
      const o = c.createOscillator(), g = c.createGain(), t = c.currentTime + i * 0.32;
      o.frequency.value = f;
      g.gain.setValueAtTime(0.12, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.5);
      o.connect(g).connect(this.master);
      o.start(t);
      o.stop(t + 0.55);
    });
  }

  /** t: 注目している列車、dist: カメラから列車までの距離、inside: 車内か */
  update(t, dist, inside) {
    if (!this.ctx || !this.on) return;
    const c = this.ctx, T = c.currentTime, set = (p, v, k = 0.08) => p.setTargetAtTime(v, T, k);
    if (!t) return set(this.master.gain, 0);
    const near = inside ? 1 : 1 / (1 + (dist / 22) ** 1.6);
    set(this.master.gain, this.volume * near);
    const v = t.v, V = Math.min(1, v / 70), loc = t.route.locate(t.u);
    const tunnel = structureAt(loc.edge, loc.s).type === "tunnel" ? 1.9 : 1;
    const muffle = inside ? 0.5 : 1;
    set(this.roll.k.frequency, 110 + 900 * V * muffle);
    set(this.roll.g.gain, Math.min(1.1, v / 34) * 0.62 * tunnel);
    set(this.wind.k.frequency, 500 + 1500 * V);
    set(this.wind.g.gain, V * V * 0.55 * tunnel * (inside ? 0.6 : 1));
    t.route.frame(t.u, (this._f ||= {}));
    set(this.squeal.g.gain, Math.min(0.05, Math.abs(this._f.k) * 9) * Math.min(1, v / 8) * (inside ? 0.3 : 1) * (Math.abs(this._f.k) > 1 / 500 ? 1 : 0));
    // エンジン（6 気筒 4 行程: 1 回転に 3 回の爆発）
    const D = t.def.sound === "diesel", load = t.effP;
    const f = D ? (t.rpm / 60) * 3 : 40;
    this.eng.forEach((e, i) => {
      set(e.o.frequency, f * [0.5, 1, 2][i], 0.18);
      set(e.g.gain, D ? [0.16, 0.12, 0.035][i] * (0.55 + 0.75 * load) * (inside ? 0.7 : 1) : 0);
    });
    set(this.engLp.frequency, 260 + 900 * load);
    set(this.idle.g.gain, D ? 0.14 + 0.1 * load : 0.1);
    // VVVF: 低速は搬送波の音、その上は電動機の回転に比例した音
    const m = (v / (2 * Math.PI * t.def.wheelR)) * (t.model === "e4" ? 3.615 : 2.79) * 2;
    const act = D || v < 0.02 ? 0 : Math.min(1, Math.abs(t.force) / (t.mass * 0.25) + (t.effB > 0.05 ? 0.5 : 0));
    const carrier = v < 9 ? 1050 + v * 20 : m * 9 % 1400 + 500;
    set(this.inv[0].o.frequency, carrier, 0.05);
    set(this.inv[1].o.frequency, Math.max(30, m * 6), 0.05);
    set(this.inv[2].o.frequency, Math.max(30, m * 14), 0.05);
    set(this.inv[0].g.gain, act * (v < 9 ? 0.03 : 0.012));
    set(this.inv[1].g.gain, act * 0.035);
    set(this.inv[2].g.gain, act * 0.016);
    // 継目の音: カメラに近い車両の 4 軸ぶん
    const J = KINDS[loc.edge.kind].joints;
    const pos = J ? loc.s : 0;
    if (J && this._e === loc.edge && v > 0.5) {
      const hit = Math.floor(pos / J) !== Math.floor(this._s / J);
      if (hit) {
        const a = 2 / v, b = 11.5 / v, g = 0.35 + 0.35 * Math.min(1, v / 20);
        for (const w of [0, a, b, a + b]) this._burst(150 + v * 3, g * 1.5, 0.09, w), this._burst(1100, g * 0.4, 0.035, w);
      }
    }
    this._e = loc.edge;
    this._s = pos;
    // ブレーキの緩め音
    if (this._b > 0.25 && t.effB < 0.12) {
      this.air();
      this._b = 0;
    } else this._b = Math.max(t.effB, this._b > 0.25 ? this._b : 0);
  }
}
