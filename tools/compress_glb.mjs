// サイトに載せる GLB を小さくする。models/ の元の GLB は変えない。
//
//   node tools/compress_glb.mjs <元の GLB> <出力する GLB> <画像を置くフォルダー>
//
// - 形: 座標などを決まった刻みに丸め、meshopt（EXT_meshopt_compression）で圧縮する。
//   読み込んだ側では、ふつうの float の頂点に戻る。三角形と頂点の並びは、よく縮むように入れ替える。
// - 画像: GLB の外へ出し、中身の同じものは 1 つのファイルを共有する。画像そのものは変えない。
// - 節（ノード）・材質・動きなどは変えない。
//
// 書き出したものを復元して元と比べ、合わなければ失敗で終わる。標準出力に、読み込みに要るバイト数を書く。
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { pathToFileURL } from "node:url";
import { MeshoptEncoder } from "meshoptimizer/encoder";
import { MeshoptDecoder } from "meshoptimizer/decoder";

const EXT = "EXT_meshopt_compression";
// 丸めの刻み（2 の何乗か）。座標は 1/16384 m（誤差 0.03 mm）、法線は 1/4096、UV は 1/16384
export const STEP = { POSITION: -14, NORMAL: -12, TANGENT: -12, TEXCOORD: -14 };
const SMALL = 4096; // これより小さい画像は、GLB の中に残す

const WIDTH = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT2: 4, MAT3: 9, MAT4: 16 };
const ARRAY = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const EXTENSION = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/ktx2": "ktx2" };
const bytes = (a) => new Uint8Array(a.buffer, a.byteOffset, a.byteLength);

export function readGlb(b) {
  if (b.readUInt32LE(0) !== 0x46546c67) throw new Error("GLB ではありません");
  const n = b.readUInt32LE(12), json = JSON.parse(b.subarray(20, 20 + n).toString("utf8"));
  return { json, bin: b.length > 28 + n ? b.subarray(28 + n, 28 + n + b.readUInt32LE(20 + n)) : Buffer.alloc(0) };
}

/** アクセサの値の写し。圧縮した GLB では、復元した値 */
export function values({ json, bin }, i, cache = new Map()) {
  const a = json.accessors[i], T = ARRAY[a.componentType], k = WIDTH[a.type], n = k * a.count;
  if (a.bufferView === undefined || a.sparse) return null;
  const v = json.bufferViews[a.bufferView], q = v.extensions?.[EXT];
  if (v.byteStride && v.byteStride !== k * T.BYTES_PER_ELEMENT) return null; // ほかの値と混ざった並びは扱わない
  let src = bin, at = (v.byteOffset || 0) + (a.byteOffset || 0);
  if (q) {
    if (!cache.has(a.bufferView)) {
      const out = new Uint8Array(q.count * q.byteStride);
      MeshoptDecoder.decodeGltfBuffer(out, q.count, q.byteStride, bin.subarray(q.byteOffset, q.byteOffset + q.byteLength), q.mode, q.filter);
      cache.set(a.bufferView, out);
    }
    src = cache.get(a.bufferView);
    at = a.byteOffset || 0;
  }
  const out = new T(n);
  bytes(out).set(src.subarray(at, at + out.byteLength));
  return out;
}

/** 2^e の刻みに丸める。返り値: {packed: meshopt の指数フィルターの形（指数 8 ビット + 仮数 24 ビット）, back: 復元した値} */
function round(a, e) {
  let top = 0;
  for (const x of a) top = Math.max(top, Math.abs(x));
  if (!Number.isFinite(top)) throw new Error("数でない値があります");
  while (top * 2 ** -e >= 2 ** 23 - 1) e++; // 大きすぎる値は、刻みを粗くして収める（float の精度と同じになる）
  const packed = new Uint32Array(a.length), back = new Float32Array(a.length), s = 2 ** -e, t = 2 ** e;
  for (let i = 0; i < a.length; i++) {
    const m = Math.round(a[i] * s);
    packed[i] = ((e & 255) << 24) | (m & 0xffffff);
    back[i] = m * t;
  }
  return { packed, back, step: t };
}

/** 頂点を map（元の番号 → 新しい番号）で並べ替える */
function moved(a, map, count) {
  const k = a.length / map.length, out = new a.constructor(count * k);
  for (let i = 0; i < map.length; i++) if (map[i] !== 0xffffffff) for (let c = 0; c < k; c++) out[map[i] * k + c] = a[i * k + c];
  return out;
}

/** メッシュごとの、置くときの拡大率の最大。大きくして置く部品は、そのぶん細かく丸める */
export function scales(json) {
  const own = (n) => {
    const m = n.matrix;
    return m ? Math.max(...[0, 4, 8].map((i) => Math.hypot(m[i], m[i + 1], m[i + 2]))) : Math.max(...(n.scale || [1]).map(Math.abs));
  };
  const out = new Map(), walk = (i, s) => {
    const n = json.nodes[i];
    s *= own(n);
    if (n.mesh !== undefined) out.set(n.mesh, Math.max(out.get(n.mesh) || 0, s));
    for (const c of n.children || []) walk(c, s);
  };
  const child = new Set((json.nodes || []).flatMap((n) => n.children || []));
  (json.nodes || []).forEach((_n, i) => child.has(i) || walk(i, 1));
  return out;
}

/** 拡大率に合わせて、座標の刻みをどれだけ細かくするか（2 の何乗か） */
export const finer = (scale = 1) => -Math.ceil(Math.log2(Math.max(1, scale)));

/** 返り値: {glb: Buffer, images: [{name, data}], error: {POSITION: 最大の誤差, ...}} */
export async function compress(source, texUri = "tex") {
  await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
  const src = readGlb(source), json = structuredClone(src.json);
  if ((json.extensionsRequired || []).includes(EXT)) throw new Error("すでに圧縮されています");
  const views = json.bufferViews || [], view = (i) => src.bin.subarray(views[i].byteOffset || 0, (views[i].byteOffset || 0) + views[i].byteLength);
  const accessors = json.accessors || [];

  // ---- どのアクセサを、どう圧縮するか
  const plan = accessors.map(() => null), uses = accessors.map(() => 0), size = scales(json);
  const use = (i, kind, step) => {
    uses[i]++;
    if (plan[i]) {
      if (plan[i].kind !== kind) plan[i].kind = "raw";
      plan[i].step = Math.min(plan[i].step, step);
      return;
    }
    const data = values(src, i);
    plan[i] = { kind: data ? kind : "raw", step, data };
  };
  (json.meshes || []).forEach((mesh, k) => {
    const fine = finer(size.get(k));
    for (const p of mesh.primitives) {
      if (p.indices !== undefined) use(p.indices, (p.mode ?? 4) === 4 && accessors[p.indices].componentType !== 5121 ? "TRIANGLES" : "raw", 0);
      for (const [name, i] of Object.entries(p.attributes)) {
        const a = accessors[i], kind = name.replace(/_\d+$/, ""), float = a.componentType === 5126;
        const wide = WIDTH[a.type] * ARRAY[a.componentType].BYTES_PER_ELEMENT;
        if (float && kind in STEP) use(i, kind, STEP[kind] + (kind === "POSITION" ? fine : 0));
        else use(i, wide % 4 ? "raw" : `ATTRIBUTE${wide}`, 0);
      }
      for (const t of p.targets || []) for (const i of Object.values(t)) use(i, "raw", 0);
    }
  });

  // ---- 三角形と頂点の並べ替え。重なり順で見え方が変わる半透明の面と、頂点を分け合う形はそのまま
  const clear = (i) => i !== undefined && json.materials[i].alphaMode === "BLEND";
  for (const p of (json.meshes || []).flatMap((m) => m.primitives)) {
    const mats = [p.material, ...(p.extensions?.KHR_materials_variants?.mappings || []).map((q) => q.material)];
    const at = Object.values(p.attributes), ix = plan[p.indices];
    if (ix?.kind !== "TRIANGLES" || p.targets || mats.some(clear) || [p.indices, ...at].some((i) => uses[i] > 1 || !plan[i].data || plan[i].kind === "raw")) continue;
    const wide = Uint32Array.from(ix.data), [map, count] = MeshoptEncoder.reorderMesh(wide, true, true);
    ix.data = ix.data.constructor.from(wide);
    for (const i of at) {
      plan[i].data = moved(plan[i].data, map, count);
      accessors[i].count = count;
    }
  }

  // ---- 同じ種類をひと続きにまとめて圧縮する
  const chunks = [], out = [];
  let at = 0, plain = 0;
  const put = (b) => {
    const pad = -at & 3;
    if (pad) chunks.push(Buffer.alloc(pad));
    chunks.push(b);
    at += pad + b.length;
    return at - b.length;
  };
  const groups = new Map(), error = {};
  plan.forEach((q, i) => {
    if (!q || q.kind === "raw") return;
    const a = accessors[i];
    if (q.kind in STEP) {
      const r = round(q.data, q.step);
      q.packed = r.packed;
      q.back = r.back;
      for (let c = 0; c < r.back.length; c++) error[q.kind] = Math.max(error[q.kind] || 0, Math.abs(r.back[c] - q.data[c]));
      if (a.min) {
        const k = WIDTH[a.type];
        a.min = Array(k).fill(Infinity);
        a.max = Array(k).fill(-Infinity);
        r.back.forEach((x, c) => {
          a.min[c % k] = Math.min(a.min[c % k], x);
          a.max[c % k] = Math.max(a.max[c % k], x);
        });
      }
    } else q.packed = q.back = q.data;
    const key = `${q.kind}${q.packed.BYTES_PER_ELEMENT}/${WIDTH[a.type]}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(i);
  });
  for (const list of groups.values()) {
    const { kind, packed } = plan[list[0]], tri = kind === "TRIANGLES";
    const stride = packed.BYTES_PER_ELEMENT * WIDTH[accessors[list[0]].type];
    let n = 0;
    for (const i of list) {
      accessors[i].bufferView = out.length;
      accessors[i].byteOffset = n;
      n += plan[i].packed.byteLength;
    }
    const all = new Uint8Array(n);
    for (const i of list) all.set(bytes(plan[i].packed), accessors[i].byteOffset);
    const data = MeshoptEncoder.encodeGltfBuffer(all, n / stride, stride, tri ? "TRIANGLES" : "ATTRIBUTES", 0);
    const v = { buffer: 1, byteOffset: plain, byteLength: n };
    if (!tri) v.byteStride = stride;
    v.target = tri ? 34963 : 34962;
    v.extensions = { [EXT]: { buffer: 0, byteOffset: put(Buffer.from(data)), byteLength: data.length, byteStride: stride, count: n / stride, mode: tri ? "TRIANGLES" : "ATTRIBUTES", ...(kind in STEP && { filter: "EXPONENTIAL" }) } };
    out.push(v);
    plain += n + (-n & 3);
  }

  // ---- 残り（動きなど）はそのまま写し、画像は外へ出す
  const kept = new Map();
  const keep = (i) => {
    if (!kept.has(i)) {
      const v = { ...views[i], buffer: 0, byteOffset: put(Buffer.from(view(i))) };
      kept.set(i, out.push(v) - 1);
    }
    return kept.get(i);
  };
  accessors.forEach((a, i) => {
    if (plan[i] && plan[i].kind !== "raw") return;
    if (a.bufferView !== undefined) a.bufferView = keep(a.bufferView);
    for (const s of [a.sparse?.indices, a.sparse?.values]) if (s) s.bufferView = keep(s.bufferView);
  });
  const images = [];
  for (const im of json.images || []) {
    if (im.bufferView === undefined) continue;
    const data = view(im.bufferView), ext = EXTENSION[im.mimeType];
    if (data.length < SMALL || !ext) {
      im.bufferView = keep(im.bufferView);
      continue;
    }
    const name = `${createHash("sha256").update(data).digest("hex").slice(0, 20)}.${ext}`;
    delete im.bufferView;
    im.uri = `${texUri}/${name}`;
    images.push({ name, data });
  }

  const bin = Buffer.concat([...chunks, Buffer.alloc(-at & 3)]);
  json.bufferViews = out;
  json.buffers = [{ byteLength: bin.length }];
  if (plain) {
    json.buffers.push({ byteLength: plain, extensions: { [EXT]: { fallback: true } } });
    for (const k of ["extensionsUsed", "extensionsRequired"]) json[k] = [...(json[k] || []), EXT];
  }
  let text = Buffer.from(JSON.stringify(json));
  text = Buffer.concat([text, Buffer.alloc(-text.length & 3, 0x20)]);
  const head = Buffer.alloc(20), mid = Buffer.alloc(8);
  [0x46546c67, 2, 28 + text.length + bin.length, text.length, 0x4e4f534a].forEach((x, i) => head.writeUInt32LE(x, 4 * i));
  mid.writeUInt32LE(bin.length, 0);
  mid.writeUInt32LE(0x004e4942, 4);
  const glb = Buffer.concat([head, text, mid, bin]);

  // ---- 復元して、書いたつもりの値と比べる
  const dst = readGlb(glb), cache = new Map();
  plan.forEach((q, i) => {
    if (!q || q.kind === "raw") return;
    const got = values(dst, i, cache), n = q.back.length;
    let ok = got.length === n;
    if (q.kind === "TRIANGLES") {
      for (let k = 0; ok && k < n; k += 3) ok = [0, 1, 2].some((r) => [0, 1, 2].every((c) => got[k + c] === q.back[k + ((c + r) % 3)])); // 始まりの頂点だけは変わりうる
    } else for (let k = 0; ok && k < n; k++) ok = got[k] === q.back[k] || (got[k] === 0 && q.back[k] === 0);
    if (!ok) throw new Error(`アクセサ ${i}（${q.kind}）が元に戻りません`);
  });
  return { glb, images, error };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [from, to, dir] = process.argv.slice(2);
  if (!dir) {
    console.error("使い方: node tools/compress_glb.mjs <元の GLB> <出力する GLB> <画像を置くフォルダー>");
    process.exit(2);
  }
  const { glb, images } = await compress(fs.readFileSync(from), path.relative(path.dirname(to), dir).split(path.sep).join("/"));
  const write = (file, data) => {
    // 同時に走る別の圧縮と、同じ画像を書き合っても壊れないように、書き終えてから名前を付ける
    fs.writeFileSync(`${file}.${process.pid}`, data);
    fs.renameSync(`${file}.${process.pid}`, file);
  };
  fs.mkdirSync(dir, { recursive: true });
  let total = glb.length;
  for (const [name, data] of new Map(images.map((q) => [q.name, q.data]))) {
    if (!fs.existsSync(path.join(dir, name))) write(path.join(dir, name), data);
    total += data.length;
  }
  write(to, glb);
  console.log(total);
}
