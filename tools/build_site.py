#!/usr/bin/env python3
"""GitHub Pages 用の 3D モデルビューアを組み立てます。

- `site/` の静的ファイルを出力先にコピーします。
- `models/<id>/game/*.glb` を集めて `models/<id>/` に置き、一覧を `models.json` に書きます。
- モデルはまず作業ツリー（既定ブランチ）から探します。
  作業ツリーにないモデルは、ほかのブランチ（`refs/remotes/*`）のうち
  最後のコミットが新しいものから探します。ブランチを既定ブランチにマージすれば、
  以後は既定ブランチの版が使われます。
- 表示名・塗装名・視点は `site/catalog.json` で決めます。
  カタログにないモデルも、ファイル名から名前をつけて表示します。
  `"parts": true` のモデルは、カタログに書いた種類だけをビューアに並べます（残りは
  シミュレーターが使う部品で、`models.json` に `"part": true` を付けて出します）。
- `--compress` を付けると、サイトに載せる GLB を小さくします（`tools/compress_glb.mjs`。Node.js と、
  はじめに `npm ci --prefix tools` が要ります）。`models/` の GLB は変えません。
  公開するサイトは、この形です。ダウンロードのボタンは、リポジトリにある元の GLB を渡します。

使い方:
    python3 tools/build_site.py --out _site [--compress]
    python3 -m http.server -d _site
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GLB_RE = re.compile(r"^models/([^/]+)/game/([^/]+)\.glb$")
LOD1_SUFFIX = "_lod1"
# site/ のうち出力しないファイル
SITE_EXCLUDE = {"catalog.json"}
COMPRESS = ROOT / "tools" / "compress_glb.mjs"
PAGES_LIMIT = 1_000_000_000  # GitHub Pages に載せられる大きさ


def git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], check=True, capture_output=True, text=True
    ).stdout


@dataclass
class GlbFile:
    size: int
    path: Path | None = None  # 作業ツリーのファイル
    blob: str | None = None  # ほかのブランチの blob


@dataclass
class Source:
    branch: str
    commit: str
    date: str
    default: bool
    files: dict[str, dict[str, GlbFile]] = field(default_factory=dict)  # id -> stem -> file

    def add(self, model: str, stem: str, f: GlbFile) -> None:
        self.files.setdefault(model, {})[stem] = f


def default_branch_name(explicit: str | None) -> str:
    if explicit:
        return explicit
    try:
        ref = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD").strip()
        return ref.split("/", 1)[1]
    except subprocess.CalledProcessError:
        pass
    name = git("rev-parse", "--abbrev-ref", "HEAD").strip()
    return name if name != "HEAD" else "HEAD"


def worktree_source(branch: str) -> Source:
    commit, date = git("log", "-1", "--format=%H%x09%cI").strip().split("\t")
    src = Source(branch=branch, commit=commit, date=date, default=True)
    for p in sorted((ROOT / "models").glob("*/game/*.glb")):
        m = GLB_RE.match(p.relative_to(ROOT).as_posix())
        if m:
            src.add(m[1], m[2], GlbFile(size=p.stat().st_size, path=p))
    return src


def branch_sources(default_branch: str) -> list[Source]:
    out = git(
        "for-each-ref",
        "--sort=-committerdate",
        "--format=%(refname:short)%09%(objectname)%09%(committerdate:iso-strict)",
        "refs/remotes",
    )
    sources = []
    for line in out.splitlines():
        ref, commit, date = line.split("\t")
        remote, _, branch = ref.partition("/")
        # origin/HEAD は既定ブランチの別名、既定ブランチ自体は作業ツリーで扱う
        if not branch or branch == "HEAD" or branch == default_branch:
            continue
        src = Source(branch=branch, commit=commit, date=date, default=False)
        for entry in git("ls-tree", "-r", "-l", commit, "--", "models").splitlines():
            meta, path = entry.split("\t", 1)
            _mode, kind, blob, size = meta.split()
            m = GLB_RE.match(path)
            if kind == "blob" and m:
                src.add(m[1], m[2], GlbFile(size=int(size), blob=blob))
        sources.append(src)
    return sources


def variant_key(model: str, stem: str) -> str:
    if stem == model:
        return "default"
    if stem.startswith(model + "_"):
        return stem[len(model) + 1 :]
    return stem


def repo_url() -> str | None:
    if os.environ.get("GITHUB_REPOSITORY"):
        server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        return f"{server}/{os.environ['GITHUB_REPOSITORY']}"
    try:
        url = git("remote", "get-url", "origin").strip()
    except subprocess.CalledProcessError:
        return None
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", url)
    return f"https://github.com/{m[1]}" if m else None


def copy_glb(f: GlbFile, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if f.path is not None:
        shutil.copyfile(f.path, dest)
    else:
        with open(dest, "wb") as fh:
            subprocess.run(
                ["git", "-C", str(ROOT), "cat-file", "blob", f.blob], check=True, stdout=fh
            )
    if dest.stat().st_size != f.size:
        raise RuntimeError(f"{dest}: size mismatch")


def read_glb(path: Path) -> tuple[dict, bytes]:
    """GLB の JSON と、バイナリの部分"""
    b = path.read_bytes()
    n = struct.unpack_from("<I", b, 12)[0]
    return json.loads(b[20 : 20 + n]), b[28 + n :]


def floats(j: dict, data: bytes, i: int) -> list[tuple[float, ...]]:
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    k = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
    at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    return list(struct.iter_unpack(f"<{k}f", data[at : at + 4 * k * a["count"]]))


def turned(q: tuple[float, ...], p: tuple[float, ...]) -> tuple[float, ...]:
    """点 p を四元数 q (x, y, z, w) で回す"""
    x, y, z, w = q
    cx, cy, cz = y * p[2] - z * p[1] + w * p[0], z * p[0] - x * p[2] + w * p[1], x * p[1] - y * p[0] + w * p[2]
    return (p[0] + 2 * (y * cz - z * cy), p[1] + 2 * (z * cx - x * cz), p[2] + 2 * (x * cy - y * cx))


def lamps(path: Path) -> dict | None:
    """灯のにじみを描くための一覧。灯の目印のノード（<名前>_Lamp_<役割>_<L|R>）が無いモデルでは None。

    返り値: {"spots": [{at, dir, r, color, on, move}], "moves": [{clip, keys}]}
      at = 位置、dir = 光の向き、r = 灯の半径、color = 点いているときの色、on = 点く切り替えの名前
      move = 灯の載った車両が動くときの、moves の番号。keys = [[時刻, dx, dy, dz], ...] は位置のずれ
    """
    j, data = read_glb(path)
    names = [v["name"] for v in j.get("extensions", {}).get("KHR_materials_variants", {}).get("variants", [])]
    nodes = j["nodes"]
    up = {c: i for i, n in enumerate(nodes) for c in n.get("children", ())}
    out, moves = [], []
    for i, n in enumerate(nodes):
        m = re.search(r"_Lamp_(\w+)_[LR]$", n.get("name", ""))
        if not m or not names:
            continue
        # 同じ車両の灯のメッシュで、<役割>_on の材質になる切り替えを探す
        on, color = set(), None
        for c in nodes[up[i]]["children"]:
            for p in j["meshes"][nodes[c]["mesh"]]["primitives"] if "mesh" in nodes[c] else ():
                for q in p.get("extensions", {}).get("KHR_materials_variants", {}).get("mappings", ()):
                    mat = j["materials"][q["material"]]
                    if mat["name"].endswith(f"_{m[1]}_on"):
                        on.update(q["variants"])
                        color = [round(255 * min(1, c) ** (1 / 2.2)) for c in mat["emissiveFactor"]]
        at, ahead, move, k = (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), None, i
        while k is not None:                      # 目印から根元まで、置き方を重ねる
            n = nodes[k]
            r, t = n.get("rotation", (0, 0, 0, 1)), n.get("translation", (0, 0, 0))
            for a in j.get("animations", ()):
                for c in a["channels"]:
                    if c["target"]["node"] == k and c["target"]["path"] == "translation":
                        s = a["samplers"][c["sampler"]]
                        keys = list(zip(floats(j, data, s["input"]), floats(j, data, s["output"])))
                        keys = keys[:-1:6] + keys[-1:]
                        keys = [[round(u[0], 3), *(round(p - q, 3) for p, q in zip(v, t))] for u, v in keys]
                        if any(abs(x) > 1e-3 for key in keys for x in key[1:]):
                            move = {"clip": a["name"], "keys": keys}
            at = tuple(p + q for p, q in zip(turned(r, at), t))
            ahead = turned(r, ahead)
            k = up.get(k)
        if not on:                                # どの切り替えでも点かない灯
            continue
        spot = {"at": [round(v, 3) for v in at], "dir": [round(v, 3) for v in ahead], "r": round(nodes[i].get("scale", (1,))[0], 3), "color": color, "on": [names[v] for v in sorted(on)]}
        if move:
            if move not in moves:
                moves.append(move)
            spot["move"] = moves.index(move)
        out.append(spot)
    return {"spots": out, "moves": moves} if out else None


def compress(path: Path) -> int:
    """GLB をその場で小さくする。画像は隣の tex/ に出す。返り値は、読み込みに要るバイト数（画像を含む）"""
    r = subprocess.run(["node", str(COMPRESS), str(path), str(path), str(path.parent / "tex")], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{path.name} を圧縮できません\n{r.stderr}")
    return int(r.stdout)


def build(out: Path, default_branch: str, use_branches: bool, small: bool = False) -> dict:
    catalog = json.loads((SITE / "catalog.json").read_text(encoding="utf-8"))
    entries = {m["id"]: m for m in catalog["models"]}

    sources = [worktree_source(default_branch)]
    if use_branches:
        sources += branch_sources(default_branch)

    # モデルごとに、最初に見つかったソース（既定ブランチ → 新しいブランチの順）を使う
    chosen: dict[str, Source] = {}
    for src in sources:
        for model in src.files:
            chosen.setdefault(model, src)

    order = [m for m in entries if m in chosen]
    order += sorted(m for m in chosen if m not in entries)

    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SITE, out, ignore=lambda d, names: [n for n in names if n in SITE_EXCLUDE])

    models, placed, repo = [], [], repo_url()
    for model in order:
        meta = entries.get(model, {})
        if meta.get("hidden"):
            continue
        src = chosen[model]
        files = src.files[model]
        stems = [s for s in files if not s.endswith(LOD1_SUFFIX)]
        known = [v["key"] for v in meta.get("variants", [])]
        keyed = {variant_key(model, s): s for s in stems}
        keys = [k for k in known if k in keyed] + sorted(k for k in keyed if k not in known)
        names = {v["key"]: v for v in meta.get("variants", [])}

        variants = []
        for key in keys:
            stem = keyed[key]
            v = {"key": key, "name": names.get(key, {}).get("name", key)}
            for extra in ("note", "layout"):
                if names.get(key, {}).get(extra):
                    v[extra] = names[key][extra]
            if meta.get("parts") and key not in names:
                v["part"] = True
            for lod, name in (("full", stem), ("lite", stem + LOD1_SUFFIX)):
                if name in files:
                    url = f"models/{model}/{name}.glb"
                    copy_glb(files[name], out / url)
                    v[lod] = {"url": url, "bytes": files[name].size}
                    if small and repo:
                        v[lod]["raw"] = {"url": f"{repo}/raw/{src.commit}/models/{model}/game/{name}.glb", "bytes": files[name].size}
                    placed.append((out / url, v[lod]))
            if "lights" in meta and "full" in v:
                v["lamps"] = lamps(out / v["full"]["url"])
            if "full" not in v:  # LOD1 だけのときは軽量版を詳細版として出す
                v["full"] = v.pop("lite")
            variants.append(v)

        entry = {k: v for k, v in meta.items() if k not in ("variants", "hidden", "parts")}
        entry.setdefault("id", model)
        entry.setdefault("name", model)
        entry["variants"] = variants
        entry["source"] = {
            "branch": src.branch,
            "commit": src.commit,
            "date": src.date,
            "default": src.default,
        }
        models.append(entry)

    if small:
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            for (_path, f), n in zip(placed, pool.map(compress, [p for p, _f in placed])):
                f["bytes"] = n

    env = None
    if catalog.get("environment"):
        hdr = ROOT / catalog["environment"]
        if hdr.exists():
            env = "assets/" + hdr.name
            (out / "assets").mkdir(exist_ok=True)
            shutil.copyfile(hdr, out / env)

    data = {
        "title": catalog.get("title"),
        "generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "repository": repo,
        "environment": env,
        "models": models,
    }
    (out / "models.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return data


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "_site", help="出力先（既存の中身は消します）")
    ap.add_argument("--default-branch", help="既定ブランチの名前（省略時は origin/HEAD から）")
    ap.add_argument("--no-branches", action="store_true", help="作業ツリーのモデルだけを使う")
    ap.add_argument("--compress", action="store_true", help="GLB を小さくする（公開するサイトと同じ形）")
    args = ap.parse_args()
    if args.compress and not (shutil.which("node") and (COMPRESS.parent / "node_modules" / "meshoptimizer").is_dir()):
        print("--compress には Node.js と、`npm ci --prefix tools` が要ります", file=sys.stderr)
        return 1

    out = args.out.resolve()
    data = build(out, default_branch_name(args.default_branch), not args.no_branches, args.compress)
    for m in data["models"]:
        size = sum(p.stat().st_size for p in (out / "models" / m["id"]).rglob("*") if p.is_file())
        where = "既定ブランチ" if m["source"]["default"] else f"ブランチ {m['source']['branch']}"
        print(f"{m['id']:<10} {len(m['variants'])} 種  {size / 1e6:7.1f} MB  {where}")
    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"サイト全体 {total / 1e6:.1f} MB（GitHub Pages の上限は {PAGES_LIMIT / 1e6:.0f} MB） -> {args.out}")
    if total > 0.85 * PAGES_LIMIT:
        print("::warning::サイトが GitHub Pages の上限に近づいています")
    if not data["models"]:
        print("モデルが見つかりません", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
