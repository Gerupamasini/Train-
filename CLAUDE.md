# このリポジトリでの作業ルール

## 絶対ルール（Blender・3D モデル）

ここに書いたことは例外なく守る。速さ・精度・手軽さ・環境の制約など、どんな理由があっても破らない。
解除できるのは、ユーザー本人がこのファイルとフック（`.claude/settings.json`）を書き換えたときだけ。

### ルール 1: Blender の作業は、必ず `.claude/skills/` の Blender スキルで行う

- Blender と 3D モデルにかかわる作業（新規作成、形の変更、UV、マテリアル、書き出し、レンダーなど）は、スキルを読み込んでから始める。スキルなしで始めない。
- Claude 自身のデフォルトのやり方も、このリポジトリの従来のやり方（`blender/` の Python スクリプトで形を組み立てる方式）も使わない。
- どの作業も、最初に `blender-director` スキルを使う。そこから担当のスキル（乗り物なら `vehicle-artist` など）へ回す。
- 共通の手順・命名規則・検証チェックリストは `.claude/skills/references/` に従う。

### ルール 2: 3D モデルは毎回スカルプトで作る。コードで形を作らない

- 禁止:
  - 頂点座標・断面・ロフト・ブーリアン・プリミティブの組み合わせなどをスクリプトで計算して、形を組み立てること
  - `geometry-nodes` や `procedural-modeling` のスキルで形を生成すること
  - `meshy-3d` など、AI 生成でモデルを作ること
  - `blender/<形式>/` の既存スクリプトを実行・拡張・流用してモデルを作ること（既存モデルを直すときも、形の変更はスカルプトで行う）
- 土台は単純なプリミティブ（立方体・円柱・球など）だけにする。形はすべて、Blender のスカルプトモードのブラシ（Grab、Clay Strips、Scrape、Crease、Dam Standard など）と、Multires・Dyntopo・Voxel Remesh で出す。

### ルール 3: スカルプトするときは、必ず `sculpting` スキルを使う

- スカルプトを始める前に、毎回 `sculpting` スキルと `.claude/skills/sculpting/references/brush-guide.md` を読み込む。
- その Workflow、Detail Pass Order、MUST DO / MUST NOT DO に従う。
- 鉄道車両や航空機のような硬い面は、`sculpting` スキルの「Hard Surface Sculpting」で作る（Scrape で平面、Crease でパネルライン、Dam Standard で傷やへこみ）。そのあと `retopology` スキルでリトポロジーする。
- `sculpting` スキルの「Don't Sculpt」の表（ハードサーフェスのパネルライン、ローポリなど）より、ルール 2・3 を優先する。
  - 軽量版（LOD1）やゲーム用・3D プリント用のメッシュは、スカルプトの結果から `retopology` と `lod-pipeline` のスキルで作る。

### ルール 4: Blender は Blender MCP 経由で操作する

- `.claude/skills/references/mcp-integration.md` と `mcp-tools.md` に従う。
- MCP の呼び出し（`execute_blender_code` など）は、スカルプトのブラシ操作、Multires などの設定、シーンの確認、書き出しに使ってよい。
  - 形をスクリプトで計算して作るのに使うのは禁止（ルール 2）。

### ルール 5: Blender MCP がつながっていないときは、モデルを作らずに止まる

- スキルの「Fallback Mode」（bpy スクリプトを出力する）は使わない。コード方式で代わりに作ることもしない。
- ユーザーに、Blender の起動と BlenderMCP アドオンの接続を頼む。
  - 手順: `.claude/skills/references/mcp-integration.md`、元リポジトリの [docs/BLENDER_MCP_SETUP.md](https://github.com/arjun988/blender-skills/blob/main/docs/BLENDER_MCP_SETUP.md)

### フックによる強制

`.claude/settings.json` のフックが、次のことを機械的に行う。

- 毎回のプロンプトに、このルールの要約を差し込む（`.claude/hooks/blender-rules-reminder.md`）。
- `blender/` 配下のファイルの書き込み・編集と、`blender/` 配下のスクリプトの実行をブロックする（`.claude/hooks/blender_guard.py`）。

フックにブロックされたら、回避策を探さない。ルールに従ってやり方を変える。

## スキルの出どころ

- `.claude/skills/` は [arjun988/blender-skills](https://github.com/arjun988/blender-skills) の `.claude/skills/` をそのままコピーしたもの（コミット `7b6c2b1`、v1.3.0、MIT ライセンス: `.claude/skills/LICENSE-blender-skills`）。
- 更新するときは、元リポジトリの新しい版を読んで内容を確認してから、フォルダごと置き換える。
