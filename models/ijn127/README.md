# 三年式12.7cm連装砲 — 外観模型 v2（全形状の再制作）

A型・B型改二・C型。前回のモデルは形状不一致の指摘を受け、メッシュを流用せず、新しい多断面外装形状をPythonで組み立てた。
艦船展示・ゲーム用の静的外観模型であり、内部機構、実測寸法、動作、製造用仕様は含まない。

- 編集: `ijn127_a.blend` / `ijn127_b2.blend` / `ijn127_c.blend`
- GLB: `game/` 内の各型式詳細版と `_lod1` 軽量版
- 生成スクリプト: [blender/ijn127](../../blender/ijn127)
- [6方向レビュー](review/multiview.jpg)
- [4段階の比較画像](review/iteration_renders.jpg)
- [粗い外観比の評価](review/proportion_review.json)
- [史料・未確定事項](REFERENCES.md)
- [GLB検証](review/validation.json)

## 作り直しの要点
- A型: 丸みを帯びた裾と傾斜した前面、屋根を横切る太い補強部、側面の補強帯。
- B型改二: 丸い前方肩部と二段外装、前中央の枠状レリーフ、突出した上部の角形外装・手摺。
- C型: B型改二と共通する段差配置を別断面で作成し、屋根を低くして丸窓と丸みのある上部外装を区別。
- 各型: 白っぽい防水布の立体形状、外観上の輪郭、側部曲線に沿う補強帯。砲身外観の端面は不透明な固体表現。

## 再生成
リポジトリルールの `python3 blender/ijn127/export.py` 形式（bpy環境が必要）。
今回のホストでは bpy 5.x が利用できず Blender 4.3.2 の内蔵Pythonで実行した。

```sh
blender -b --python blender/ijn127/export.py
blender -b --python blender/ijn127/render.py
python3 blender/ijn127/review.py
blender -b --python blender/ijn127/verify.py
python3 tools/build_site.py --out _site
```

模型作例と歴史写真の照合による外観近似であり、正確な三面図や測量から製作したものではない。
