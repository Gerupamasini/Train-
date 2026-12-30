// サイト用の GLB の圧縮（tools/compress_glb.mjs）で、形・画像・構成が変わらないことを確かめる。
//
//   npm ci --prefix tools
//   node --test tests/tools/*.test.mjs             モデルごとに、いちばん小さい GLB
//   GLB=models/e4 node --test tests/tools/*.test.mjs   その下の GLB をすべて（models で全部）
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { STEP, compress, finer, readGlb, scales, values } from "../../tools/compress_glb.mjs";

const ROOT = path.resolve(import.meta.dirname, "../..");
const find = (dir) => fs.readdirSync(dir, { recursive: true }).filter((f) => f.endsWith(".glb")).map((f) => path.join(dir, f));
const size = (f) => fs.statSync(f).size;
const list = process.env.GLB
  ? (process.env.GLB.endsWith(".glb") ? [path.resolve(ROOT, process.env.GLB)] : find(path.resolve(ROOT, process.env.GLB)))
  : fs.readdirSync(path.join(ROOT, "models")).map((m) => path.join(ROOT, "models", m, "game")).filter((d) => fs.existsSync(d)).map((d) => find(d).sort((a, b) => size(a) - size(b))[0]).filter(Boolean);

/** 丸めた値（-0 は 0 にそろえる） */
const rounded = (a, e) => {
  if (!e) return a;
  while (a.reduce((m, x) => Math.max(m, Math.abs(x)), 0) * 2 ** -e >= 2 ** 23 - 1) e++;
  return Float32Array.from(a, (x) => Math.round(x * 2 ** -e) * 2 ** e + 0);
};

/** 面の一覧。頂点の値を並べた文字列で表し、頂点の番号や、面の中でどの頂点から始まるかには左右されない。step = 丸めてから並べるときの刻み */
function faces(glb, p, step, cache) {
  const at = Object.entries(p.attributes).sort().map(([k, i]) => {
    const a = glb.json.accessors[i], v = values(glb, i, cache), e = step && a.componentType === 5126 ? step[k.replace(/_\d+$/, "")] : 0;
    return [rounded(v, e), v.length / a.count];
  });
  const ix = values(glb, p.indices, cache), n = ix.reduce((m, i) => Math.max(m, i), 0) + 1, point = [];
  for (let i = 0; i < n; i++) point.push(at.map(([v, k]) => Array.from(v.subarray(i * k, i * k + k), (x) => x + 0).join()).join("|"));
  const out = [];
  for (let i = 0; i < ix.length; i += 3) {
    const t = [point[ix[i]], point[ix[i + 1]], point[ix[i + 2]]];
    out.push([0, 1, 2].map((s) => `${t[s]}/${t[(s + 1) % 3]}/${t[(s + 2) % 3]}`).sort()[0]); // 3 通りの始まりのうち、並びの最初のもの
  }
  return out;
}

const digest = (L) => createHash("sha1").update(L.join("\n")).digest("hex");
const strip = (j) => {
  const { accessors, bufferViews, buffers, images, extensionsUsed, extensionsRequired, ...rest } = structuredClone(j);
  return rest;
};

async function same(source) {
  const a = readGlb(source), { glb, images, error } = await compress(source, "tex"), b = readGlb(glb);
  assert.deepEqual(strip(b.json), strip(a.json), "ノード・メッシュ・材質・動きの構成");
  const ca = new Map(), cb = new Map(), blend = (p) => a.json.materials?.[p.material]?.alphaMode === "BLEND";
  const size = scales(a.json);
  a.json.meshes.forEach((m, k) => m.primitives.forEach((p, n) => {
    const step = { ...STEP, POSITION: STEP.POSITION + finer(size.get(k)) }; // 大きくして置く部品は、そのぶん細かい
    const A = faces(a, p, step, ca), B = faces(b, b.json.meshes[k].primitives[n], null, cb);
    assert.equal(B.length, A.length, "三角形の数");
    if (!blend(p)) (A.sort(), B.sort()); // 半透明の面は、並び順も同じでなければならない
    assert.equal(digest(B), digest(A), `メッシュ ${m.name} の面`);
  }));
  // 動きなど、頂点でないアクセサ
  const used = new Set(a.json.meshes.flatMap((m) => m.primitives).flatMap((p) => [p.indices, ...Object.values(p.attributes)]));
  a.json.accessors.forEach((_a, i) => used.has(i) || assert.deepEqual(values(b, i, cb), values(a, i, ca), `アクセサ ${i}`));
  // 画像は 1 バイトも変わらない
  const view = (g, i) => g.bin.subarray(g.json.bufferViews[i].byteOffset || 0, (g.json.bufferViews[i].byteOffset || 0) + g.json.bufferViews[i].byteLength);
  (a.json.images || []).forEach((im, i) => {
    const c = b.json.images[i], got = c.uri ? images.find((q) => `tex/${q.name}` === c.uri).data : view(b, c.bufferView);
    assert.ok(view(a, im.bufferView).equals(got), `画像 ${im.name}`);
  });
  return { a: source.length, b: glb.length, images, error };
}

for (const f of list) {
  test(path.relative(ROOT, f), async (t) => {
    const r = await same(fs.readFileSync(f));
    assert.ok((r.error.POSITION || 0) <= 2 ** -15 + 1e-6, `座標の誤差 ${r.error.POSITION}`);
    assert.ok(r.b < r.a);
    t.diagnostic(`${(r.a / 1e6).toFixed(1)} -> ${(r.b / 1e6).toFixed(1)} MB、座標の誤差 ${((r.error.POSITION || 0) * 1000).toFixed(3)} mm`);
  });
}

/** 三角形 2 つの小さな GLB */
function tiny({ scale, blend }) {
  const pos = new Float32Array([0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1.00001, 0]), nor = new Float32Array(12).map((_, i) => (i % 3 === 2 ? 1 : 0)), ix = new Uint16Array([0, 1, 2, 0, 2, 3]);
  const bin = Buffer.concat([pos, nor, ix].map((a) => Buffer.from(a.buffer)));
  const json = Buffer.from(JSON.stringify({
    asset: { version: "2.0" }, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, scale: [scale, scale, scale] }], materials: [{ alphaMode: blend ? "BLEND" : "OPAQUE" }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, NORMAL: 1 }, indices: 2, material: 0 }] }],
    accessors: [{ bufferView: 0, componentType: 5126, count: 4, type: "VEC3", min: [0, 0, 0], max: [1, 1.00001, 0] }, { bufferView: 1, componentType: 5126, count: 4, type: "VEC3" }, { bufferView: 2, componentType: 5123, count: 6, type: "SCALAR" }],
    bufferViews: [{ buffer: 0, byteOffset: 0, byteLength: 48 }, { buffer: 0, byteOffset: 48, byteLength: 48 }, { buffer: 0, byteOffset: 96, byteLength: 12 }], buffers: [{ byteLength: 108 }],
  }).padEnd(1024));
  const head = Buffer.alloc(20), mid = Buffer.alloc(8);
  [0x46546c67, 2, 28 + 1024 + 108, 1024, 0x4e4f534a].forEach((x, i) => head.writeUInt32LE(x, 4 * i));
  mid.writeUInt32LE(108, 0), mid.writeUInt32LE(0x4e4942, 4);
  assert.equal(json.length, 1024);
  return Buffer.concat([head, json, mid, bin]);
}

test("大きくして置く部品は、そのぶん細かく丸める", async () => {
  const at = async (scale) => (await compress(tiny({ scale }))).error.POSITION * scale;
  assert.ok((await at(1)) > 0);
  assert.ok((await at(1000)) <= 2 ** -15);
});

test("半透明の面は、三角形の並びを変えない", async () => {
  const g = readGlb((await compress(tiny({ scale: 1, blend: true }))).glb);
  assert.deepEqual([...values(g, 2)], [0, 1, 2, 0, 2, 3]);
});

test("圧縮した GLB を、もう一度は圧縮しない", async () => {
  await assert.rejects(async () => compress((await compress(tiny({ scale: 1 }))).glb), /すでに圧縮/);
});
