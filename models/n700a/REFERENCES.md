# N700 系新幹線「N700A」783 形（1 号車）資料一覧

モデルの寸法・形状・窓の位置・塗装は、以下の資料を突き合わせて決めました。
画像そのものはリポジトリに含めていません（各ページの著作権・ライセンスに従ってください）。
写真から読み取った点の画素と、解いたカメラの位置は `blender/n700a/photos.json` に、値の決め方は `blender/n700a/spec.py` のコメントにも書いています。

モデルは 1 号車（新大阪・博多方）の先頭車 783 形です。塗装は次の 2 種です。先頭部の形は、N700 系の各番台で同じとみなしています。

| 塗装 | 手本にした車両 |
| --- | --- |
| `g`（はじめから N700A として造られた 1000 番台、大きな「A」のロゴ） | 783-1013（G13 編成） |
| `x`（N700 系 0 番台を改造した「N700A タイプ」の 2000 番台、小さな「A」のロゴ） | 783-2006（X6 編成） |

## 諸元

| 項目 | 公表値 | モデル |
| --- | --- | --- |
| 全長（先頭車、連結面まで） | 27,350 mm | 27,350.0 mm |
| 全幅 | 3,360 mm | 3,359.6 mm |
| 車体高（先頭側／連結面側） | 3,500 mm／3,600 mm | 3,498.1 mm／3,598.1 mm |
| 台車中心間 | 17,500 mm | 17,500.0 mm |
| 固定軸距 | 2,500 mm | 2,500.0 mm |
| 車輪径 | 860 mm | 860.0 mm（踏面の基準の円） |
| 軌間 | 1,435 mm | 1,435 mm |
| 台車（先頭車） | TTR7003 付随台車 | 共通部品を上の寸法で配置 |
| 座席の間隔（先頭車） | 1,023 mm | 1,018.7 mm（窓の間隔を写真から読んだ値） |

「モデル」は、書き出した glb を `blender/n700a/verify.py` で測った値です（軌間と座席の間隔は `spec.py` の値）。

- 諸元・番台・台車・ロゴの違い — Wikipedia「新幹線N700系電車」<https://ja.wikipedia.org/wiki/新幹線N700系電車>
- 先頭車の座席の間隔 — 鉄道コム <https://www.tetsudo.com/column/887/>、<https://www.tetsudo.com/column/1715/>、乗りものニュース <https://trafficnews.jp/post/93034/2>、鉄道チャンネル <https://tetsudo-ch.com/13003582.html>

線図・三面図は、公開されているものを見つけられませんでした。そのため先頭形状は写真計測で求めています。

## 先頭形状の写真計測

9 枚の写真で、輪郭・灰色の境・カバーの継ぎ目・帯・窓や扉の角を読み取り、**カメラの位置と車体の曲面を同時に**最小二乗で解きました（`blender/n700a/photo.py`）。
縮尺は、公表値の車両の長さ・全幅・車体高で決めています。

| 記号 | 写真 | 輪郭 [画素] | 灰色の境 [画素] | 継ぎ目 [画素] | 倍率 [画素/m] | 輪郭のずれの目安 |
| --- | --- | --- | --- | --- | --- | --- |
| P01 | Commons [`N700-front.JPG`](https://commons.wikimedia.org/wiki/File:N700-front.JPG) | 2.19 | 0.78 | 1.07 | 410 | 5 mm |
| P02 | Commons [`Series N700 unit X0 at SCMAGLEV and Railway Park.jpg`](https://commons.wikimedia.org/wiki/File:Series_N700_unit_X0_at_SCMAGLEV_and_Railway_Park.jpg) | 2.16 | 1.00 | 1.26 | 313 | 7 mm |
| P05 | Commons [`Series-N700A-F20.jpg`](https://commons.wikimedia.org/wiki/File:Series-N700A-F20.jpg) | 0.93 | 0.49 | 1.60 | 103 | 9 mm |
| P06 | Commons [`JRC N700 series Z28.jpg`](https://commons.wikimedia.org/wiki/File:JRC_N700_series_Z28.jpg) | 6.07 | 1.13 | 0.90 | 247 | 25 mm |
| P08 | Commons [`Shinkansen N700kei Z63.jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen_N700kei_Z63.jpg) | 2.07 | 0.85 | 0.72 | 234 | 9 mm |
| P09 | Commons [`JR central N700series Z0 gifu-hashima.jpg`](https://commons.wikimedia.org/wiki/File:JR_central_N700series_Z0_gifu-hashima.jpg) | 2.36 | 1.47 | 0.98 | 196 | 12 mm |
| P10 | Commons [`JR Central N700 -01.jpg`](https://commons.wikimedia.org/wiki/File:JR_Central_N700_-01.jpg) | 0.94 | 0.62 | 1.82 | 189 | 5 mm |
| P12 | Commons [`Shinkansen N700-1000 G21 at Nishi-Askashi Station 2019-11-15 (49766093857).jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen_N700-1000_G21_at_Nishi-Askashi_Station_2019-11-15_(49766093857).jpg) | （なし） | 1.41 | 0.86 | 195 | 灰色の境で 7 mm |
| S1 | railfile.jp [783-4004（F4 編成）の真横の写真](https://railfile.jp/west/formation/2020/02/n700_f4a.html) | 0.72 | 0.52 | 1.20 | 60 | 12 mm |

- ずれは、求めた曲面を写真に投影した線と、読み取った点との差の二乗平均です。
- **P06 の輪郭**のずれが大きいのは、車体の後ろ寄りの屋根です（最大 12〜14 画素）。前寄りは 3 画素以内です。列車が曲線か勾配の途中にいるためとみて、公表値の車体高と真横の写真を優先しました。
- 書き出した外板の塗装面は、面積の 99 % が求めた曲面から 1.7 mm 以内にあります（`blender/n700a/verify.py`）。
- 表のずれは、**計算に使ったのと同じ写真**での値です。使わなかった写真での値は、下の一つ抜き検証で調べています。実車の測定値との比較はしていません。

### 一つ抜き検証

写真を 1 枚ずつ外して曲面を解き直し、外した写真をどれだけ言い当てるかを調べました（`python3 blender/n700a/photo.py --holdout`）。
外した写真のカメラの位置だけは、曲面を固定したまま合わせています。「曲面の動き」は、その写真を外したときに、先端から 1〜10 m の曲面が動いた距離です。

| 外した写真 | 外した写真での輪郭のずれ | 灰色の境／継ぎ目 [画素] | 曲面の動き 中央値 / 95 % / 最大 [mm] |
| --- | --- | --- | --- |
| P01 | 4.62 画素（11 mm） | 1.30／1.30 | 3.2 / 21.9 / 37.4 |
| P02 | 3.47 画素（11 mm） | 1.56／1.51 | 1.4 / 9.3 / 27.3 |
| P05 | 1.33 画素（13 mm） | 0.56／1.63 | 1.2 / 7.1 / 11.6 |
| P06 | 6.85 画素（28 mm） | 1.53／1.01 | 1.9 / 12.7 / 25.6 |
| P08 | 2.51 画素（11 mm） | 0.55／0.69 | 0.4 / 2.7 / 11.3 |
| P09 | 2.77 画素（14 mm） | 1.20／1.06 | 1.8 / 12.1 / 23.7 |
| P10 | 1.37 画素（7 mm） | 0.69／2.30 | 4.1 / 10.0 / 14.2 |
| P12 | （輪郭は使っていない） | 1.52／0.88 | 0.3 / 2.1 / 3.4 |
| S1 | 0.79 画素（13 mm） | 0.52／1.18 | 1.6 / 7.1 / 14.2 |

- **言い当ての誤差**：外した写真での輪郭のずれは 7〜14 mm です。P06 だけは 28 mm で、上に書いた後ろ寄りの屋根のずれを含みます。
- **曲面の動き**：どの写真を外しても、95 % 点で 22 mm 以内、最大で 37 mm です。正面の低い位置から写した P01 を外したときが、いちばん大きく動きます。

## 塗装・灯具・部品の資料

| 使ったところ | 資料 |
| --- | --- |
| 窓・扉・帯・大きな「A」のロゴ・床下カバーの前後位置 | railfile.jp の 783-4004（上の S1）。1 画素が 1.67 cm |
| 小さな「A」のロゴ、2000 番台の側面 | railfile.jp [X6 編成](https://railfile.jp/central/formation/2020/02/n700_x6.html) |
| 大きな「A」のロゴの色と文字、連結面寄りの屋根と幌 | Commons [`N700A 02.JPG`](https://commons.wikimedia.org/wiki/File:N700A_02.JPG) |
| 全周幌 | Commons [`N700 ZENNSYU-HORO.JPG`](https://commons.wikimedia.org/wiki/File:N700_ZENNSYU-HORO.JPG)、[`全周ホロ新大阪１.JPG`](https://commons.wikimedia.org/wiki/File:全周ホロ新大阪１.JPG)、[`新幹線の車両連結部 2011 (5421419032).jpg`](https://commons.wikimedia.org/wiki/File:新幹線の車両連結部_2011_(5421419032).jpg) |
| 台車のカバー | Commons [`N700-daisya cover.JPG`](https://commons.wikimedia.org/wiki/File:N700-daisya_cover.JPG) |
| 客室 | Commons [`JR-783-1010 Inside.jpg`](https://commons.wikimedia.org/wiki/File:JR-783-1010_Inside.jpg)、[`Shinkansen N700 series Standard-sized car seat.JPG`](https://commons.wikimedia.org/wiki/File:Shinkansen_N700_series_Standard-sized_car_seat.JPG) |
| 仕上がりの見比べ（計測には使わない） | Commons [`Shinkansen N700 set G41 at Hiroshima Station 2025-03-27.jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen_N700_set_G41_at_Hiroshima_Station_2025-03-27.jpg) |

- 前照灯の中の 2 灯の位置は、写真 4 枚の三角測量で求めました。
- 屋根の汚れの色は、783-4004 の屋根の色の比に合わせています。汚れは編成ごとに違い、X6 編成の写真では、ほとんど見えません。

## 資料が食い違ったところ・決めたこと

- **真横の写真の車両**：S1 は JR 西日本の 4000 番台（783-4004）です。車体の形・窓割り・大きな「A」のロゴが 1000 番台と同じとみて、1000 番台の寸法に使いました。1000 番台の G25 編成の真横の写真もありましたが、ラッピング編成なので使っていません。
- **大きな「A」のロゴ**：左側面は写真のとおりです。右側面は、同じ絵を文字が読める向きに置き、帯の切れ目を左右反対にしました。右側面の位置は推定です。
- **先頭の下の小さな角穴**：左右 1 つずつ、斜め写真で位置を求めました。

## 確定できなかったこと

- **室内**：床の高さ・荷棚・座席の寸法と、出入り台・乗務員室の配置は、窓と扉の位置と写真からの推定です。座席は 3+2 列を 13 列、65 席としました。この定員は、数字のわかる資料では確かめていません。
- **運転台**：計器盤・画面・ハンドルの配置は推定です。
- **床下カバー**：右側面は、左側面と同じ配置とみなしました。床の下面と、台車の空間の中は推定です。
- **連結面**：貫通口の寸法、全周幌の厚み（55 mm）、連結器の高さは推定です。
- **前照灯の中**：灯室の奥の形は推定です。消えた状態の灯を作っています。
- **台車**：ボルスタレス台車の共通部品を N700 系の寸法で置いたものです。TTR7003 の軸箱の支持方式の細部は再現していません。
