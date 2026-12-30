# E5 系新幹線（U 編成）資料一覧

モデルの寸法・形状・塗装は、以下の資料を突き合わせて決めました。
画像そのものはリポジトリに含めていません（各ページの著作権・ライセンスに従ってください）。
写真から読み取った点は `blender/e5/photos.json` に、解いた曲面とカメラは `blender/e5/shape.json` に、値の決め方は `blender/e5/spec.py` のコメントにもあります。

モデルは、量産車 U3 編成（登場時の 10 両、座席 731 席）を手本にしています。

根拠は 3 段階に分けています。ソースのコメントにも同じ印をつけています。

- **[公]** 公表値
- **[写真]** 実車の写真から測った値
- **[推]** 資料がなく推定した値

## 諸元

| 項目 | 基準 | モデル |
| --- | --- | --- |
| 編成の長さ | 253 m [公] | 252.999 m |
| 車両の長さ | 先頭車 26,500 mm、中間車 25,000 mm [公] | 同じ（車両間のすき間・重なり 0.0 mm） |
| 全幅 | 3,350 mm [公] | 3,351.6 mm |
| 全高 | 3,650 mm [公] | 3,650.7 mm（パンタグラフと防音板を除く） |
| 台車中心間 | 17,500 mm [公] | 17,500.0 mm |
| 固定軸距 | 2,500 mm [公] | 2,500.0 mm |
| 車輪径 | 860 mm [公] | 861.1 mm（中心から 750 mm の円） |
| 先頭部の長さ | 約 15 m [公] | 断面が変わる範囲を先端から 15.5 m とした |
| 台車 | 中間車 DT209（電動）、先頭車 TR7008（付随）[公] | 共通部品を上の寸法で配置。側面のカバーに隠れる |
| パンタグラフ | PS208（シングルアーム）、3・7 号車 [公] | 3 号車を上げ、7 号車を畳んでいる。すり板の高さ 5.00 m は [推] |
| 座席 | 731 席 [公] | 29・100・85・100・59・100・85・100・55・18 = 731 席 |
| 座席の間隔 | 普通車 1,040 mm、グリーン車 1,160 mm、グランクラス 1,300 mm [公] | 同じ |

長さ・幅・高さ・台車・車輪・座席の数は、書き出した glb を `blender/e5/verify.py` で測った値です。

- 諸元・形式・編成・座席 — Wikipedia「新幹線E5系・H5系電車」<https://ja.wikipedia.org/wiki/新幹線E5系・H5系電車>、<https://www.wikiwand.com/en/articles/E5_Series_Shinkansen>
- 開発の経緯と先頭形状 — JR EAST Technical Review No. 31 <https://www.jreast.co.jp/development/tech/pdf_31/Tech-31-11-12.pdf>
- 編成と車両の設備 — <http://train.mi-ktt.ne.jp/jre/e5>

## 先頭形状の写真計測

公開されている線図が見つからないので、写真から求めました。輪郭・塗り分けの線・前頭カバーの継ぎ目・前面窓の外周・車両の連結面・窓の列（E5 系はホームの縁も）を写真から読み取り、
**カメラの位置と車体の曲面を同時に**最小二乗で解いています（`blender/e5/photo.py`、曲面の式は `blender/e5/hull.py`）。
縮尺は、公表値の全幅・全高・車両の長さ・座席の間隔で決めています。

| 記号 | 写真（Wikimedia Commons） | 写っている向き・車両 | 輪郭 | 白の上端 | 帯の上端 | カバーの継ぎ目 | 前面窓 [画素] | 倍率 [画素/m] | 輪郭のずれの目安 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| O1 | [`JRE-TEC-E5 omiya.JPG`](https://commons.wikimedia.org/wiki/File:JRE-TEC-E5_omiya.JPG) | 左前の横。E523-3（U3） | 10.36 | 2.16 | 5.27 | 4.95 | 5.44 | 236 | 44 mm |
| O2 | [`Series-E5-U44 Hayabusa-2.jpg`](https://commons.wikimedia.org/wiki/File:Series-E5-U44_Hayabusa-2.jpg) | 左前。E523-44（U44） | 8.43 | 2.36 | 8.42 | 5.17 | 6.02 | 244 | 35 mm |
| S2 | [`Shinkansen series E5 set U9 at Shin-Hakodate-Hokuto Station 2018-02-09 (25312601527).jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen_series_E5_set_U9_at_Shin-Hakodate-Hokuto_Station_2018-02-09_%2825312601527%29.jpg) | 斜め前の近く。E514-9（U9） | 7.92 | 4.17 | 5.67 | 5.29 | 14.53 | 137 | 58 mm |
| S1 | [`Shinkansen train Hayabusa 18.jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen_train_Hayabusa_18.jpg) | 斜め前の近く。E514 形 | 6.70 | 5.52 | 5.77 | 8.69 | 15.63 | 209 | 32 mm |
| S3 | [`E5 Shinkansen to Tokyo at Shin-Hakodate-Hokuto Station.jpg`](https://commons.wikimedia.org/wiki/File:E5_Shinkansen_to_Tokyo_at_Shin-Hakodate-Hokuto_Station.jpg) | 斜め前。E514-24（U24） | 9.76 | 5.31 | 7.95 | 7.16 | 6.44 | 274 | 36 mm |
| N1 | [`Series-E5-U2 Hayabusa-30.jpg`](https://commons.wikimedia.org/wiki/File:Series-E5-U2_Hayabusa-30.jpg) | 右前の遠く。E523-2（U2） | 4.75 | 3.59 | 2.50 | 4.72 | 6.16 | 167 | 28 mm |
| N2 | [`Shinkansen, the Hayabusa and the Super-Komachi super express.jpg`](https://commons.wikimedia.org/wiki/File:Shinkansen%2C_the_Hayabusa_and_the_Super-Komachi_super_express.jpg) | 斜め前の遠く。E523-13（U13） | 6.76 | 2.95 | 1.74 | 4.21 | 8.21 | 180 | 38 mm |

- ずれは、求めた曲面を写真に投影した線と、読み取った点との差の二乗平均です。**計算に使ったのと同じ写真**での値で、実車の測定値や、計算に使わなかった写真との比較はしていません。
- 書き出した外板の塗装面（吸気口の羽根と、奥まった扉の板を除く）は、面積の 99 % が求めた曲面から 1.3 mm 以内にあります（`verify.py`）。
- 編成の違う 7 枚を 1 つの形で解いているので、塗り分けや継ぎ目には、編成ごとの違いも含まれます。

## 部分ごとの根拠

| 部分 | 根拠 |
| --- | --- |
| 塗り分け（常盤グリーン・飛雲ホワイト・はやてピンク）の線 | [写真]。色の数値は写真を見て決めた近似値 |
| 前面窓、窓の中の前照灯 4 灯と尾灯、ワイパー、編成番号 | [写真] |
| 先頭車の扉・乗務員扉・握り棒・窓・行先表示器の位置 | [写真] U3・U2・U13 |
| はやぶさのシンボルマーク | [写真] [`Logo Hayabusa.jpg`](https://commons.wikimedia.org/wiki/File:Logo_Hayabusa.jpg) の輪郭を読み、コードで描き直した。位置は U2・U3 の写真 |
| グリーン車の四つ葉・号車札・点検ふた | [写真] [`E5 Shinkansen Green Car at Shin-Hakodate-Hokuto Station.jpg`](https://commons.wikimedia.org/wiki/File:E5_Shinkansen_Green_Car_at_Shin-Hakodate-Hokuto_Station.jpg) |
| 中間車の扉の並び | 扉の数と並びは編成の資料、窓は席数と座席の間隔から割り付けた [推] |
| パンタグラフ脇の防音板 | 形と、3 号車の新青森寄りにあることは [写真]。寸法は [推]。7 号車も同じ向きとした [推] |
| パンタグラフの腕・台枠・碍子 | [推]（シングルアームで、上げた姿勢と畳んだ姿勢） |
| 床下カバーの継ぎ目・吸気口 | 高さと形は [写真]、割り付けは [推] |
| 鼻の下の排障器、台車の細部 | [推] |
| 客室・グランクラス・運転台 | 席の並びと間隔は [公]。形・寸法・柄は [推] |
| 全周幌の色 | [写真] |

作っていないもの: 屋根の特高圧ケーブル、連結器カバーの開閉、フルアクティブサスペンションなどの台車の細部。
