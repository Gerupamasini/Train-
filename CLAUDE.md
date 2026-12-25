# このリポジトリでの作業ルール

## 絶対ルール（3D モデルの作り方）

3D モデルは、次の流れで作る。速さ・手軽さなど、どんな理由があっても別のやり方に変えない。
変えてよいのは、ユーザーが指示したときだけ。

```
Blender の Python スクリプトで形を組み立てる → GLB に書き出す → サイトの model-viewer で表示する
```

### ルール 1: 形は Blender の Python スクリプトで組み立てる

- 形式ごとに `blender/<id>/` にスクリプトを置く。既存の形式（`kiha101`、`h8k2`、`h6k`、`h4`、`lun`）と同じ構成にする。
  - `spec.py`: 寸法・線図・位置・色
  - 部品ごとのモジュール（車体、台車、翼、エンジンなど）
  - `build.py`: 組み立て、`export.py`: 書き出し、`scene.py` / `render.py`: 表示とレンダー
- 共通の処理は `blender/lib/`（`bl.py` など）を使う。足りないものはそこに足す。
- Blender は Python モジュールとして使う（`pip install bpy`、Blender 5.x / Python 3.13）。
- 形はスクリプトを実行するだけで毎回同じに再現できるようにする。次のやり方で形を作らない。
  - Blender の画面での手作業（スカルプトを含む）
  - Blender MCP 経由の対話的な操作
  - AI 生成（`meshy-3d` スキルなど）

### ルール 2: GLB に書き出す

- `python3 blender/<id>/export.py` で書き出す。
- 出力先は `models/<id>/game/` にする。
  - `<id>_<塗装>.glb`: 詳細版（LOD0）。塗装 1 種につき 1 ファイル。
  - `<id>_<塗装>_lod1.glb`: 外装だけの軽量版。
- マテリアルは glTF でそのまま使える PBR に変換する。汚れなどの手続き型の表現はテクスチャにベイクする。

### ルール 3: サイトの model-viewer で表示する

- 表示は `site/` の Web ビューア（[model-viewer](https://modelviewer.dev/)、中身は three.js）で行う。別のビューアは作らない。
  - 例外: トレインシミュレーター（`site/sim/`）は、three.js を直接使ってよい。車両や設備のモデルは、ルール 1・2 で作った GLB を読み込んで使う。
- 表示名・塗装名・説明・視点は `site/catalog.json` に書く。
- 書き出したら、サイトを組み立てて表示を確かめる。

  ```bash
  python3 tools/build_site.py --out _site
  ```

  ```bash
  python3 -m http.server -d _site 8000
  ```

### ルール 4: Blender スキルは知識として使う

- `.claude/skills/` の Blender スキルは、作業の計画・寸法・チェックリストの参考として使う。
  - 計画は `blender-director`、乗り物は `vehicle-artist`、書き出しは `export-pipeline`、軽量版は `lod-pipeline`、マテリアルは `materials`、仕上げの確認は `qa-review` など。
- スキルに書かれた Blender MCP の操作手順やスカルプトは使わない。同じことをスクリプトで行う。
- スキルとこのルールが食い違うときは、このルールを優先する。

### フック

`.claude/settings.json` のフックが、毎回のプロンプトにこのルールの要約を差し込む（`.claude/hooks/blender-rules-reminder.md`）。

## スキルの出どころ

- `.claude/skills/` は [arjun988/blender-skills](https://github.com/arjun988/blender-skills) の `.claude/skills/` をそのままコピーしたもの（コミット `7b6c2b1`、v1.3.0、MIT ライセンス: `.claude/skills/LICENSE-blender-skills`）。
- 更新するときは、元リポジトリの新しい版を読んで内容を確認してから、フォルダごと置き換える。
