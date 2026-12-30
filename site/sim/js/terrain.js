// 実在の地形: 標高・土地利用のタイル（tools/joetsu/land.py が作る）から、任意の点の高さと土地の使われ方を返す。描画に依存しない。
//
// 標高は 3 段（64 m・8 m・2 m 間隔）。細かい段がある場所ではそれを使い、その縁では粗い段へなめらかにつなぐ。
// データは「シート」に分かれていて、カメラと列車のまわりの分だけを順に読む（want → load）。まだ読んでいない場所は粗い段で答える。
const N = 128, M = N + 1;
const key = (i, j) => (i + 4096) * 8192 + (j + 4096);
const ease = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const gap = (s, i, j, x, z) => Math.hypot(Math.max(i * s - x, 0, x - (i + 1) * s), Math.max(j * s - z, 0, z - (j + 1) * s));

export class RealTerrain {
  /**
   * index: land.json の中身。
   *   h: [{size, step, unit, tiles: [[i, j], ...]}] 標高の段（粗い順）
   *   cover: [{size, step}] 土地利用の段（粗い順）
   *   far, near: {size, tiles} 粗いシートと細かいシートの一覧
   * read(name): シートの中身（展開したバイト列）を返す Promise
   */
  constructor(index, read) {
    this.read = read;
    this.levels = index.h.map((L) => {
      const has = new Set(L.tiles.map(([i, j]) => key(i, j)));
      const open = (i, j) => (has.has(key(i - 1, j)) ? 0 : 1) | (has.has(key(i + 1, j)) ? 0 : 2) | (has.has(key(i, j - 1)) ? 0 : 4) | (has.has(key(i, j + 1)) ? 0 : 8);
      return { size: L.size, step: L.step, unit: L.unit, open, map: new Map() }; // open: 隣のタイルがない辺（ここで粗い段につなぐ）
    });
    this.covers = index.cover.map((c) => ({ ...c, n: c.size / c.step, map: new Map() }));
    this.sheets = [];
    for (const [kind, pre] of [["far", "f"], ["near", "n"]]) {
      for (const [i, j] of index[kind].tiles) this.sheets.push({ kind, i, j, size: index[kind].size, name: `${pre}_${i}_${j}`, state: 0, tiles: [], used: 0 });
    }
    this.pending = 0;
    this.changed = []; // 読み込みで変わった範囲 {x0, x1, z0, z1, kind}。使う側が取り出して空にする
  }

  /** シートを 1 つ読む */
  load(s) {
    if (s.job) return s.job;
    s.state = 1;
    this.pending++;
    return (s.job = this.read(s.name).then((b) => {
      this._open(s, b);
      s.state = 2;
      s.fail = 0;
      this.changed.push({ x0: s.i * s.size, x1: (s.i + 1) * s.size, z0: s.j * s.size, z1: (s.j + 1) * s.size, kind: s.kind });
    }, (e) => {
      // 通信の失敗は、間をあけてもう一度読む
      s.state = 0;
      s.job = null;
      s.fail = (s.fail || 0) + 1;
      s.retry = Date.now() + Math.min(60, 2 ** s.fail) * 1000;
      if (s.fail === 1) console.error(e);
    }).finally(() => this.pending--));
  }

  _open(s, b) {
    const n = b[0] | (b[1] << 8) | (b[2] << 16) | (b[3] << 24), head = JSON.parse(new TextDecoder().decode(b.subarray(4, 4 + n)));
    let at = 4 + n;
    for (const [l, i, j, base] of head.h) {
      this.levels[l].map.set(key(i, j), { i, j, base, data: b.subarray(at, (at += M * M * 2)), q: null, open: this.levels[l].open(i, j) });
      s.tiles.push([this.levels[l].map, key(i, j)]);
    }
    const C = this.covers[s.kind === "far" ? 0 : 1];
    for (const [i, j] of head.c) {
      C.map.set(key(i, j), b.subarray(at, (at += C.n * C.n)));
      s.tiles.push([C.map, key(i, j)]);
    }
    if (at !== b.length) throw new Error(`${s.name}: データの大きさが見出しと合いません`);
  }

  /**
   * points [{x, z, far, near}] のまわりのシートを、近いものから読む。使わなくなった遠くのものは捨てる。
   * まだ読んでいない、距離 now (m) 以内のシートの数を返す。
   */
  want(points, now = 600, most = 4) {
    const todo = [];
    let wait = 0;
    for (const s of this.sheets) {
      let d = Infinity;
      for (const p of points) d = Math.min(d, gap(s.size, s.i, s.j, p.x, p.z) - (s.kind === "far" ? p.far : p.near));
      if (d > 0) {
        if (s.state === 2 && d > (s.kind === "far" ? 16000 : 6000)) this._drop(s);
        continue;
      }
      if (s.state === 2) continue;
      const g = Math.min(...points.map((p) => gap(s.size, s.i, s.j, p.x, p.z)));
      if (g < now) wait++;
      if (!s.state && !(s.retry > Date.now())) todo.push({ s, d: s.kind === "far" ? g * 0.25 : g });
    }
    todo.sort((a, b) => a.d - b.d);
    for (const t of todo) {
      if (this.pending >= most) break;
      this.load(t.s);
    }
    return wait;
  }

  _drop(s) {
    for (const [m, k] of s.tiles) m.delete(k);
    s.tiles = [];
    s.state = 0;
    s.job = null;
  }

  /** 点 (x, z) のデータがそろっているか（細かいデータのない場所では、粗いデータがあれば真）。fine が偽なら粗いデータだけを見る */
  ready(x, z, fine = true) {
    this._ready ||= new Map(this.sheets.map((s) => [`${s.kind}${key(s.i, s.j)}`, s]));
    for (const kind of fine ? ["far", "near"] : ["far"]) {
      const size = (this[`_${kind}`] ||= this.sheets.find((s) => s.kind === kind)?.size || 1);
      const s = this._ready.get(`${kind}${key(Math.floor(x / size), Math.floor(z / size))}`);
      if (s && s.state !== 2) return false;
    }
    return true;
  }

  _tile(t) {
    if (t.q) return t.q;
    const q = (t.q = new Int32Array(M * M)), b = t.data, n = M * M;
    const d = (k) => ((b[k] | (b[n + k] << 8)) << 16) >> 16;
    let col = 0;
    for (let j = 0; j < M; j++) {
      let v = (col += d(j * M));
      q[j * M] = v;
      for (let i = 1; i < M; i++) q[j * M + i] = v += d(j * M + i);
    }
    return q;
  }

  /** 段 l での高さ。タイルがなければ粗い段で */
  _at(l, x, z) {
    const L = this.levels[l];
    const i = Math.floor(x / L.size), j = Math.floor(z / L.size), t = L.map.get(key(i, j));
    if (!t) return l ? this._at(l - 1, x, z) : 0;
    const q = this._tile(t), u = (x - i * L.size) / L.step, v = (z - j * L.size) / L.step;
    const a = Math.min(N - 1, Math.floor(u)), b = Math.min(N - 1, Math.floor(v)), fx = u - a, fz = v - b, k = b * M + a;
    let h;
    if (l === 2 || a < 1 || b < 1 || a > N - 2 || b > N - 2) h = (q[k] * (1 - fx) + q[k + 1] * fx) * (1 - fz) + (q[k + M] * (1 - fx) + q[k + M + 1] * fx) * fz;
    else {
      // 粗い段は 3 次補間で角を取る。タイルの縁の 1 マスだけ直線補間
      const c = (r) => {
        const p0 = q[r - 1], p1 = q[r], p2 = q[r + 1], p3 = q[r + 2];
        return p1 + 0.5 * fx * (p2 - p0 + fx * (2 * p0 - 5 * p1 + 4 * p2 - p3 + fx * (3 * (p1 - p2) + p3 - p0)));
      };
      const p0 = c(k - M), p1 = c(k), p2 = c(k + M), p3 = c(k + 2 * M);
      h = p1 + 0.5 * fz * (p2 - p0 + fz * (2 * p0 - 5 * p1 + 4 * p2 - p3 + fz * (3 * (p1 - p2) + p3 - p0)));
    }
    h = (t.base + h) / L.unit;
    if (!l || !t.open) return h;
    const o = t.open, e = Math.min(o & 1 ? u : N, o & 2 ? N - u : N, o & 4 ? v : N, o & 8 ? N - v : N) / 24;
    if (e >= 1) return h;
    const c = this._at(l - 1, x, z);
    return c + (h - c) * ease(e);
  }

  height(x, z) {
    return this._at(this.levels.length - 1, x, z);
  }

  /** 土地の使われ方: 森の濃さと、種類ごとの割合（0〜1）。1 画素 1 バイトで、下位 4 ビット = 森の濃さ、上位 4 ビット = 種類（0 草地 1 田畑 2 水面 3 市街地・道路） */
  land(x, z) {
    for (let l = this.covers.length - 1; l >= 0; l--) {
      const c = this.covers[l], I = Math.floor(x / c.size), J = Math.floor(z / c.size), data = c.map.get(key(I, J));
      if (!data) continue;
      const w0 = c.n;
      const u = Math.min(w0 - 1.001, Math.max(0, (x - I * c.size) / c.step - 0.5)), v = Math.min(w0 - 1.001, Math.max(0, (z - J * c.size) / c.step - 0.5));
      const i = Math.floor(u), j = Math.floor(v), fx = u - i, fz = v - j;
      let forest = 0, field = 0, water = 0, built = 0;
      for (let k = 0; k < 4; k++) {
        const p = data[(j + (k >> 1)) * w0 + i + (k & 1)], w = (k & 1 ? fx : 1 - fx) * (k >> 1 ? fz : 1 - fz), t = p >> 4;
        forest += ((p & 15) / 15) * w;
        if (t === 1) field += w;
        else if (t === 2) water += w;
        else if (t === 3) built += w;
      }
      return { field, forest, water, built };
    }
    return { field: 0, forest: 0, water: 0, built: 0 };
  }
}

/** gzip を展開する（ブラウザと Node の両方で動く） */
export async function gunzip(buffer) {
  const s = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(s).arrayBuffer());
}
