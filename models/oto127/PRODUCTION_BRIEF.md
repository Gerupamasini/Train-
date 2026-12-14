# 制作指示書：54 口径 127 mm 単装速射砲（海上自衛隊、OTO Melara 127/54 Compact）

`blender-director` スキルの Production Brief の型に沿って書いています。作り方は CLAUDE.md の絶対ルールに従います。

```
Blender の Python スクリプトで形を組み立てる → GLB に書き出す → サイトの model-viewer で表示する
```

- 寸法と形の根拠: `REFERENCES.md`
- 写真との照合: `VERIFICATION.md`

**状態**：資料収集・分析・モデル化・検証（3 回）・書き出し・サイト登録まで終わりました。

## Production Brief

| 項目 | 内容 |
| --- | --- |
| 種類 | 艦載砲（ハードサーフェスの機械。乗り物の装備品） |
| 目的 | 実物の形に忠実なモデル。見栄えより形を優先 |
| スタイル | 写実（`realistic-style`） |
| 再現する個体 | 海自 こんごう型・たかなみ型の砲（外形は同じ）。高さの比率と扉の位置は海自の写真 sf_002 を優先 |
| ポリゴン数 | LOD0 約 12.9 万三角形（防盾 9.7 万。精度を優先）、LOD1 約 3.2 万三角形 |
| マテリアル | 手続き型のノードを使わない glTF PBR です（つやのある灰色の GRP、灰色の鋼、黒い制退器、むき出しの砲口面、暗いスリットの壁と揺架）。ベイクするものはありません |
| 書き出し | `models/oto127/game/oto127_jmsdf.glb`（LOD0）、`oto127_jmsdf_lod1.glb`（LOD1）。glTF、Y 上・メートル |
| 原点 | 旋回軸と甲板面の交点 |
| 動き | 空オブジェクト 3 つ：`Oto127_Base`（固定）、`Oto127_Turret`（Z 軸まわりに旋回）、`Oto127_Gun`（砲耳軸、ローカル X まわりに −15°〜+83° 俯仰）。アニメーションは付けていません |

### 使ったスキル（知識として）

| スキル | 使いみち |
| --- | --- |
| `blender-director` | 計画 |
| `hard-surface`・`vehicle-artist` | 部品分け |
| `materials` | PBR の値 |
| `export-pipeline`・`lod-pipeline` | 書き出しと軽量版 |
| `qa-review` | 確認項目 |

MCP の操作手順とスカルプトは使っていません（ルール 4）。

## 形の作り方（`blender/oto127/`）

| ファイル | 内容 |
| --- | --- |
| `spec.py` | 寸法・輪郭の表・位置・色。すべての値に出典（`[spec]`・`[sketch]`・`[photo nnn]`・`(est.)`）を書いています |
| `shell.py` | 防盾。測った輪郭（平面・前面の張り出し・上面・後部上端の角・張り出しの下面）を近似的な距離関数で表し、角ごとに半径を決めた丸みでつないだ一つの立体です。内側の 1 点から放射状に光線を出して表面を拾い、弧長と曲率で点を配った格子にします（`blender/lib/implicit.py`） |
| `details.py` | スリット（切り抜き、ボルト留めの枠、くさび形の覆い）、継ぎ目の帯、扉、吊り金具、通風帽、はしご。どれも防盾の表面に光線で載せています |
| `base.py` | 基部リング・補強板・旋回部の胴・扉の下の昇降段 |
| `gun.py` | 砲身（先細り）・カラー・制退器（孔を切り抜き）・砲口面・揺架 |
| `materials.py` | マテリアル |
| `build.py` | 組み立て |
| `export.py` | 書き出し（GLB と `oto127.blend`） |
| `scene.py` / `render.py` | 表示とレンダー |
| `compare.py` | 写真との照合（`VERIFICATION.md`） |

## 工程

- [x] 資料と計画（`REFERENCES.md`、この文書）
- [x] 形のスクリプト（防盾は測った輪郭から作った曲面、小物は表面に載せる）
- [x] 検証と修正 3 回（`VERIFICATION.md`）
- [x] 書き出し（LOD0・LOD1・`.blend`）
- [x] サイト登録（`site/catalog.json`）と表示の確認
- [ ] 正面・真上の写真での重ね合わせ（`VERIFICATION.md` 7 章）
