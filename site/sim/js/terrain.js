// 実在の地形: 標高・土地利用のタイル（tools/joetsu/land.py が作る）から、任意の点の高さと土地の使われ方を返す。描画に依存しない。
//
// 標高は 3 段（64 m・8 m・2 m 間隔）。細かい段がある場所ではそれを使い、その縁では粗い段へなめらかにつなぐ。
const N = 128, M = N + 1;
const key = (i, j) => (i + 4096) * 8192 + (j + 4096);
const ease = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));

export class RealTerrain {
  /**
   * index: height.json の中身 [{size, step, tiles: [[i, j, base], ...]}]、bytes: height.bin（展開したもの）
   * cover: {x0, z0, step, w, h, size, fine, tiles, data}。1 画素 1 バイトで、下位 4 ビット = 森の濃さ、上位 4 ビット = 種類（0 草地 1 田畑 2 水面 3 市街地・道路）。
   *   data は全体の粗い格子のあとに、size (m) 四方・fine (m) 間隔の細かいタイルが tiles の順に並ぶ
   */
  constructor(index, bytes, cover = null) {
    this.bytes = bytes;
    this.cover = cover;
    if (cover) {
      const n = (this.fineN = cover.size / cover.fine);
      this.fine = new Map(cover.tiles.map(([i, j], k) => [key(i, j), cover.w * cover.h + k * n * n]));
      if (cover.w * cover.h + cover.tiles.length * n * n !== cover.data.length) throw new Error("土地利用データの大きさが一覧と合いません");
    }
    let at = 0;
    this.levels = index.map((L) => {
      const map = new Map();
      for (const [i, j, base] of L.tiles) {
        map.set(key(i, j), { i, j, base, at, q: null, open: 0 });
        at += M * M * 2;
      }
      // 隣のタイルがない辺（ここで粗い段につなぐ）
      for (const t of map.values()) t.open = (map.has(key(t.i - 1, t.j)) ? 0 : 1) | (map.has(key(t.i + 1, t.j)) ? 0 : 2) | (map.has(key(t.i, t.j - 1)) ? 0 : 4) | (map.has(key(t.i, t.j + 1)) ? 0 : 8);
      return { size: L.size, step: L.step, map };
    });
    if (at !== bytes.length) throw new Error("標高データの大きさが一覧と合いません");
  }

  _tile(t) {
    if (t.q) return t.q;
    const q = (t.q = new Int32Array(M * M)), b = this.bytes, n = M * M, a = t.at;
    const d = (k) => ((b[a + k] | (b[a + n + k] << 8)) << 16) >> 16;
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
    h = (t.base + h) / 20;
    if (!l || !t.open) return h;
    const o = t.open, e = Math.min(o & 1 ? u : N, o & 2 ? N - u : N, o & 4 ? v : N, o & 8 ? N - v : N) / 24;
    if (e >= 1) return h;
    const c = this._at(l - 1, x, z);
    return c + (h - c) * ease(e);
  }

  height(x, z) {
    return this._at(this.levels.length - 1, x, z);
  }

  /** 土地の使われ方: 森の濃さと、種類ごとの割合（0〜1） */
  land(x, z) {
    const c = this.cover;
    if (!c) return { field: 0, forest: 0, water: 0, built: 0 };
    const I = Math.floor(x / c.size), J = Math.floor(z / c.size), at = this.fine.get(key(I, J)), f = at !== undefined;
    const w0 = f ? this.fineN : c.w, h0 = f ? w0 : c.h, st = f ? c.fine : c.step, X = f ? I * c.size : c.x0, Z = f ? J * c.size : c.z0, o = f ? at : 0;
    const u = Math.min(w0 - 1.001, Math.max(0, (x - X) / st - 0.5)), v = Math.min(h0 - 1.001, Math.max(0, (z - Z) / st - 0.5));
    const i = Math.floor(u), j = Math.floor(v), fx = u - i, fz = v - j;
    let forest = 0, field = 0, water = 0, built = 0;
    for (let k = 0; k < 4; k++) {
      const p = c.data[o + (j + (k >> 1)) * w0 + i + (k & 1)], w = (k & 1 ? fx : 1 - fx) * (k >> 1 ? fz : 1 - fz), t = p >> 4;
      forest += ((p & 15) / 15) * w;
      if (t === 1) field += w;
      else if (t === 2) water += w;
      else if (t === 3) built += w;
    }
    return { field, forest, water, built };
  }
}

/** gzip を展開する（ブラウザと Node の両方で動く） */
export async function gunzip(buffer) {
  const s = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Uint8Array(await new Response(s).arrayBuffer());
}
