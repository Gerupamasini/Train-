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

使い方:
    python3 tools/build_site.py --out _site
    python3 -m http.server -d _site
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
GLB_RE = re.compile(r"^models/([^/]+)/game/([^/]+)\.glb$")
LOD1_SUFFIX = "_lod1"
# site/ のうち出力しないファイル
SITE_EXCLUDE = {"catalog.json"}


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


def build(out: Path, default_branch: str, use_branches: bool) -> dict:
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

    models = []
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
        "repository": repo_url(),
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
    args = ap.parse_args()

    data = build(args.out.resolve(), default_branch_name(args.default_branch), not args.no_branches)
    total = 0
    for m in data["models"]:
        size = sum(f["bytes"] for v in m["variants"] for f in (v.get("full"), v.get("lite")) if f)
        total += size
        where = "既定ブランチ" if m["source"]["default"] else f"ブランチ {m['source']['branch']}"
        print(f"{m['id']:<10} {len(m['variants'])} 種  {size / 1e6:7.1f} MB  {where}")
    print(f"合計 {total / 1e6:.1f} MB -> {args.out}")
    if not data["models"]:
        print("モデルが見つかりません", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
