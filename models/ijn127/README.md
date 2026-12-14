# 三年式 12.7cm 連装砲 — A型 / B型改二 / C型

旧日本海軍駆逐艦の外観を比較するための、静的・非機能の3D資料模型。
Blender Pythonによる再現性のある手続き制作。外観の同定を優先し、内部や動作機構は作らない。
実測模型・構造設計用のデータではなく、寸法はビューア用の推定比率である。

## 成果物

| 形式 | 編集用 | 詳細GLB | 軽量GLB |
|---|---|---|---|
| A型 | [BLEND](ijn127_a.blend) | [GLB](game/ijn127_a.glb) | [LOD1](game/ijn127_a_lod1.glb) |
| B型改二 | [BLEND](ijn127_b2.blend) | [GLB](game/ijn127_b2.glb) | [LOD1](game/ijn127_b2_lod1.glb) |
| C型 | [BLEND](ijn127_c.blend) | [GLB](game/ijn127_c.glb) | [LOD1](game/ijn127_c_lod1.glb) |

[多視点レンダー](review/multiview.jpg) · [3回の輪郭検証](review/silhouette_review.jpg) ·
[反復ごとのBlenderレンダー](review/iteration_renders.jpg) · [出力検証](review/validation.json) ·
[資料台帳・未解決点](REFERENCES.md)

![5方向のモデル比較](review/multiview.jpg)

## 制作工程と検証

同一の斜め上視点に近い正投影を用い、石橋孝氏の外観図の砲室外周を手作業でトレース。
写真・外観図の特徴を照合した上で、外装シェルの輪郭投影を3段階で調整した。

1. Pass 0: 初期の箱形シェル。
2. Pass 1: 幅、高さの比率を調整。
3. Pass 2: 前面の傾き、前後の丸みを調整。
4. Pass 3: 幅、高さ、前面傾き、後端丸みを微調整。
5. 最後に各形式固有の窓、補強枠、照準器の外装、通風筒、手すりを追加。仕上げレンダーを再確認してB型改二の照準器の位置と比較カメラを修正。

| 形式 | Pass 0 | Pass 1 | Pass 2 | Pass 3 |
|---|---:|---:|---:|---:|
| A型 | 78.9% | 87.1% | 87.9% | 89.8% |
| B型改二 | 79.5% | 88.0% | 89.7% | 91.7% |
| C型 | 84.9% | 90.9% | 92.5% | 93.2% |

IoU = 交差領域 / 和集合。砲身・台座・小物を除く主砲室の外形のみ。
原図にスケールがないため、投影の幅で正規化し中心を位置合わせしている。
手動トレース、凸包近似、正投影近似の誤差を含む。**実物寸法に対する精度や写真による実測誤差ではない。**
外観図を学習・検証の両方に使用しているため独立検証でもない。写真比較は形態確認のみ。

![投影輪郭の反復確認](review/silhouette_review.jpg)

## 再生成

リポジトリルートから。既存の `blender/lib/bl.py` を再利用する。

```sh
python3 blender/ijn127/fit.py
python3 blender/ijn127/export.py
python3 blender/ijn127/render.py
python3 blender/ijn127/review.py
python3 blender/ijn127/verify.py
python3 tools/build_site.py --out _site
```

実制作環境はBlender 4.3.2の組み込みbpy（独立bpy Pythonモジュールは未導入）で検証。
その場合は export/render/verify を `blender -b --python blender/ijn127/export.py` 等で実行。
fit/review は NumPy・SciPy・Pillow を利用する。元のルールで指定されている5.x/Python 3.13環境での実行確認は未実施。

## QA

- 6 GLBのヘッダー・バッファ・索引数確認、Blenderで再インポート成功。
- 3 BLENDの再オープン成功。
- 各3形式、詳細版・軽量版のモデルビューワ用カタログおよびサイトのビルドを確認。
- 既存アセットを含まない最小限のローカル検証環境でサイトの生成マニフェストとGLB配信パスを検証。公開ページはワークフローの反映後に確認する。
- 画像は出典画像の再掲載ではなく、独自のモデルレンダー／手動の輪郭トレース比較を掲載。

