# 二式大艇（川西 H8K2 二式飛行艇一二型）資料一覧

モデルの寸法・形状・窓位置・塗装は、以下の資料を突き合わせて決めました。
画像そのものはリポジトリに含めていません（各ページの著作権・ライセンスに従ってください）。

## 諸元

| 項目 | 値 | 出典 |
| --- | --- | --- |
| 全幅 | 38.00 m | Wikipedia（日・英）、pacificwrecks |
| 全長 | 28.13 m | 同上 |
| 全高 | 9.15 m | 同上 |
| 主翼面積 | 160 m² | 同上 |
| 発動機 | 三菱 火星二二型（MK4Q、複列 14 気筒）× 4 | 同上 |
| プロペラ | 4 翅・直径 3.40 m | 図面から計測 |

- 二式飛行艇 — Wikipedia（日本語） <https://ja.wikipedia.org/wiki/二式飛行艇>
- Kawanishi H8K — Wikipedia（英語） <https://en.wikipedia.org/wiki/Kawanishi_H8K>
- Pacific Wrecks: H8K technical information <https://img.pacificwrecks.com/aircraft/h8k/tech.html>
- Air Vectors: Kawanishi H6K & H8K（アーカイブ） <https://web.archive.org/web/20130207122150/http://www.airvectors.net:80/avh6kh8k.html>

## 図面（三面図）

| 資料 | 使い方 |
| --- | --- |
| Wikimedia Commons `Kawanishi_H8K3.svg` <https://commons.wikimedia.org/wiki/File:Kawanishi_H8K3.svg> | 主資料。側面・平面・正面をラスタ化し、竜骨線・チャイン線・上面線・平面の半幅・主翼平面形・上反角・ナセル位置・垂直尾翼の輪郭を数値で抽出。H8K3 は翼端フロートが引込式なので、フロートだけは H8K2 の図と写真を使用 |
| airpages.ru H8K2 三面図 <https://airpages.ru/eng/jp/h8k.shtml> | H8K2 の左側面（窓・扉・フロート支柱・日の丸位置）の確認 |
| History of War: H8K plans <https://www.historyofwar.org/Pictures/pictures_kawanishi_H8K_emily_plans.html> | 全体形状の照合 |

## 写真（鹿屋航空基地史料館の現存機 No.426「T-31」）

モデルは鹿屋の現存機をそのまま再現しています。
写真から窓の位置を測るときは、写真ごとにピンホールカメラ（位置・向き・焦点距離）をモデルの既知点（銃塔・アンテナ柱・アストロドーム・プロペラ・翼端・尾翼頂部など）にあてはめ、写真上の窓の角からの視線をモデルの艇体に投影して (s, z) を求めました（スクリプトの `spec.py` に結果を記録）。

| 写真 | 主に使ったところ |
| --- | --- |
| Commons `Kawasishi_H8K_at_Kanoya01.JPG` <https://commons.wikimedia.org/wiki/File:Kawasishi_H8K_at_Kanoya01.JPG> | 右舷全景。カメラあてはめで右舷の窓・通風口・日の丸・ブリスター・後部窓を計測 |
| Commons `Kawanishi_H8K2_-_nose_detail.jpg` <https://commons.wikimedia.org/wiki/File:Kawanishi_H8K2_-_nose_detail.jpg> | 機首、操縦席ガラスの枠割り、前部アンテナ柱 |
| Commons `Kawanishi_H8K2_-_side_gunner_detail.jpg` | 側方銃座（涙滴形の開口とガラス張りの張り出し） |
| Commons `Kawanishi_H8K2_-tail_gunner.jpg` | 尾部銃塔（ガラスの範囲と枠割り）、尾部の窓、喫水標 |
| Commons `Kawanishi_H8K2_ball_detail.jpg` | 上部銃塔、その前後の短いアンテナ柱と空中線 |
| Commons `Kawanishi_H8K_-_wing_float_detail.jpg` | 翼端フロート、支柱 2 本と張線 6 本、主翼下面の日の丸 |
| Commons `Kawanishi_H8K2_(Emily)_flying_boat.jpg` | 全体のプロポーション |
| Commons `Bottom_of_H8K_01.JPG` | 艇底 |
| Commons `Kawanishi_H8K_at_JMSDF_Kanoya_Air_Base_01〜04.png` | 全体の確認 |
| Commons `Kawanishi_H8K2_No.426_Display_at_Museum_of_Maritime_Science_20000209.jpg` | 船の科学館時代の左舷 |
| Commons `Kawanishi_H8K2_at_NAS_Norfolk_in_1949.jpg` | 米国調査時の状態 |
| Commons カテゴリ <https://commons.wikimedia.org/wiki/Category:Kawanishi_H8K> | 上記の出所 |
| 乗りものニュース <https://trafficnews.jp/post/121522>、<https://trafficnews.jp/photo/121522> | 鹿屋での展示状態（細部写真） |
| WW2 photos: H8K gallery <https://www.worldwarphotos.info/gallery/japan/aircrafts/h8k> | 戦時中の写真（洋上、主翼、鹵獲機） |

## 図面と写真が食い違ったところ

- 右舷中央の窓（通信士席）：H8K3 図からは 3 枚に見えたが、鹿屋の写真では 2 枚。写真の計測値（s = 2.36〜2.83 m と 2.94〜3.30 m、z = 2.25〜2.49 m）を採用。
- 機首の爆撃手窓：図からの推定より約 0.2 m 低い位置に写真から修正。
- 側方銃座：図・写真とも s = 15.25〜16.70 m。
- 艇体の日の丸：写真から中心 s = 17.70 m, z = 2.90 m、赤の半径 1.10 m、白縁 0.11 m。
- 尾部銃塔：最初はガラスを上半分（z 4.18 m 以上）だけとしていたが、鹿屋の尾部写真ではガラスの下端が後部下側の窓の下端（z ≈ 3.80 m）まであり、中段の横枠が上下の窓の間（z ≈ 4.15 m）に来る。写真を採用。
- 機銃：鹿屋の展示機は銃身が外に出ていない。モデルには戦時中の 20 mm 機銃を別オブジェクトで付けている。
- 上部銃塔の前後の短いアンテナ柱：三面図にはないが、鹿屋の写真（上部銃塔の近接写真と右舷全景）にある。右舷全景のカメラあてはめから後ろの柱は s = 19.29 m、頂部 z = 5.63 m、頂部に後ろ向きの腕（約 0.4 m）。空中線は主アンテナ柱 → 前の柱、後ろの柱の腕 → 垂直尾翼の頂部。
- 補助翼の下面に外付けのヒンジ金具（右舷全景写真）。

座標は「s = 機首からの距離（後ろ向き正）、y = 左右（左舷が正）、z = 主段（メインステップ）位置の竜骨からの高さ」です。
