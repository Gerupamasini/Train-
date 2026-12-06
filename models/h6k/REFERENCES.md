# 九七式飛行艇（川西 H6K5 九七式飛行艇二三型）資料一覧

モデルの寸法・形状・窓位置・塗装は、以下の資料を突き合わせて決めました。
画像そのものはリポジトリに含めていません（各ページの著作権・ライセンスに従ってください）。
各値の決め方は `blender/h6k/spec.py` のコメントにも書いています。

## 諸元

| 項目 | 値 | 出典 |
| --- | --- | --- |
| 全幅 | 40.00 m | Wikipedia（日・英）、combinedfleet、japanese-warship.com |
| 全長 | 25.63 m（25.625 m） | 同上 |
| 全高 | 6.27 m | 同上 |
| 主翼面積 | 170.0 m²（モデルの平面形から計算すると 168 m²） | 同上 |
| 発動機 | 三菱 金星五一型または五三型（複列 14 気筒）× 4。直径 1,218 mm | combinedfleet、Wikipedia「Mitsubishi Kinsei」 |
| プロペラ | 金属製 3 翅・可変ピッチ。直径 3.40 m（図面から計測） | combinedfleet、pacificwrecks、airpages |

- 九七式飛行艇 — Wikipedia（日本語） <https://ja.wikipedia.org/wiki/九七式飛行艇>
- Kawanishi H6K — Wikipedia（英語） <https://en.wikipedia.org/wiki/Kawanishi_H6K>
- Combined Fleet: Kawanishi H6K <http://www.combinedfleet.com/ijna/h6k.htm>
- 日本の軍艦: 九七式飛行艇 <https://japanese-warship.com/aircraft/97-h/>
- Pacific Wrecks: H6K technical information <https://pacificwrecks.com/aircraft/h6k/tech.html>
- airpages.ru: H6K <https://airpages.ru/eng/jp/h6k.shtml>
- 陸海軍機: 九七式大艇 <http://rikukaigunki.nobody.jp/kaigun/kai-teisatuki/kyuunanataitei.html>

プロペラ直径は資料によって大きく違います（airpages は 5.2 m）。
内側と外側のエンジンの間隔が約 4.1 m しかないので 5.2 m では回転面が重なってしまいます。
図面の正面図と側面図から 3.40 m としました。

## 図面（三面図）

| 資料 | 使い方 |
| --- | --- |
| 依頼時に添付された三面図（側面・平面・下面・正面、13.45 px/m） | 主資料。13 倍の画素格子に拡大して、竜骨線・チャイン線・上面線・肩の線・平面の半幅・主翼平面形・ナセル・支柱・フロート・垂直尾翼の輪郭・窓の位置を数値で抽出 |
| Wikimedia Commons `Kawanishi_H6K_3-view_line_drawing.png`（ONI 1943、31.6 px/m） <https://commons.wikimedia.org/wiki/File:Kawanishi_H6K_3-view_line_drawing.png> | 全体寸法と正面図（主翼の高さ・上反角）の照合 |
| the-blueprints / aviastar の三面図 <https://www.the-blueprints.com/blueprints-depot/ww2planes/ww2-kawanishi/kawanishi-h6k-mavis.gif> | 前部銃塔・側方銃座の位置、窓の照合（全長が全幅に対して約 4% 長いので寸法には使っていない） |
| aviastar 塗装図 <https://aviastar.org/pictures/japan/kawanishi_mavis-s.gif> | 操縦席のすぐ後ろの小さな銃塔 |
| History of War: H6K plan <https://www.historyofwar.org/Pictures/pictures_kawanishi_H6K_mavis_plan.html> | 平面形の照合 |

完成したモデルは、側面・平面・正面の 3 方向でシルエットを描いて添付の三面図に重ね、ずれを確認しています
（艇体・キャノピー・垂直尾翼・尾部銃塔・主翼・ナセル・フロート・支柱）。

## 写真

| 写真 | 主に使ったところ |
| --- | --- |
| Commons `H6K_in_Soerabaja.jpg`（スラバヤ、1946 年 1 月） <https://commons.wikimedia.org/wiki/File:H6K_in_Soerabaja.jpg> | 左舷。操縦席キャノピーの窓割り、機首の窓、舷窓、尾翼の支柱 |
| Commons `Een Japanse Kawanishi H6K5 "Mavis" viermotorige vliegboot, NIMH 2158-025483.jpg` <https://commons.wikimedia.org/wiki/File:Een_Japanse_Kawanishi_H6K5_%22Mavis%22_viermotorige_vliegboot,_NIMH_2158-025483.jpg> | 操縦席の近接写真（風防・側面の窓・屋根） |
| Commons `KawanishiH6K.jpg` <https://commons.wikimedia.org/wiki/File:KawanishiH6K.jpg> | 右舷の飛行中。側方銃座、艇体の日の丸（銃座の後ろ下）、支柱、尾部銃塔 |
| Commons `Kawanishi,_H6K,_Mavis.jpg`（SDASM） <https://commons.wikimedia.org/wiki/File:Kawanishi,_H6K,_Mavis.jpg> | ほぼ真上から。主翼平面形、主翼の日の丸、黄色の識別帯の範囲、上部銃座の輪 |
| Commons `Yokohama_H6K.jpg`（横浜空の H6K5、ソロモン 1942 年） <https://commons.wikimedia.org/wiki/File:Yokohama_H6K.jpg> | 尾翼記号（「Y-41」と読める。最後の数字は不鮮明）、左舷後部の扉の位置（s ≈ 18.8 m で、モデルの扉と一致） |
| Commons `Kawanishi_H6K_Type_97_Transport_Flying_Boat_Mavis_H6K-*.jpg`、NIMH 2158-025486 / 025797 | 支柱とフロートの形、エンジンまわり |
| Commons カテゴリ <https://commons.wikimedia.org/wiki/Category:Kawanishi_H6K> | 上記の出所 |
| History of War（上から・正面・損傷機） <https://www.historyofwar.org/Pictures/pictures_kawanishi_H6K_mavis_front.html> | 正面から見た支柱の配置、上部銃座と尾部銃塔 |
| AWM P10802.003、1000aircraftphotos `8140` | 民間型（J-BFOY、J-BFOZ）の艇体と支柱 |

現存する完全な機体はありません（ソロモン諸島タナンボゴ、クェゼリン環礁エバイ、ラバウルのマツピに沈没機）。

## プラモデル（参考にしたもの）

| キット | 参考にしたところ |
| --- | --- |
| ハセガワ 1/72 九七式大艇 二三型（JS-26 以来の金型。00880、02208、02280、02338 など） | 部品構成（操縦席の座席・操縦桿・計器板・隔壁、機関士・通信士の隔壁、側方銃座 2 個と尾部銃塔の透明部品、分割された昇降舵・方向舵・フラップ）。完成寸法 358 × 553 mm は 25.8 × 39.8 m にあたり、諸元と一致。00880 の塗装（横浜空・東港空、ソロモン 1942 年、黄色の識別帯） |
| モノクローム / トランペッター 1/144（MCT002、01322、01323） | 窓の凹み（民間型の舷窓）、側方銃座の開口、キャノピーの枠割り |
| 作例・レビュー: FineScale（Hasegawa H6K5 完成作、Trumpeter 1/144 レビュー）、Modeling Madness、Cybermodeler、佐伯氏のブログ（キットの透明部品・主翼の取り付け）、webmodelers.com（塗装コラム、作例） | 外翼の上反角は実機ではほとんどない（キットは大きすぎるという指摘）、キットのキャノピーは厚く幅が広すぎるという指摘、上面の黄色い歩行帯の線、操縦席前の黒い防眩塗装 |

- ハセガワ 02208 <http://www.hasegawa-model.co.jp/product/02208/>
- Modeling Madness: Hasegawa 00880 <https://modelingmadness.com/scott/axis/previews/hasegawa/00880.htm>
- FineScale: Completed build Kawanishi H6K5 Mavis <https://forum.finescale.com/t/completed-build-kawanishi-h6k5-mavis/185185>
- FineScale: Trumpeter 1/144 Kawanishi Type 97 Mavis <https://finescale.com/product-info/kit-reviews/2015/07/trumpeter-1-144-scale-kawanishi-type-97-mavis/>
- Cybermodeler: Trumpeter 01323 <https://cybermodeler.com/hobby/kits/tru/kit_tru_1323.shtml>
- webmodelers.com 加藤氏コラム <https://webmodelers.com/202506katoucolumn.html>、作例 <https://www.webmodelers.com/wms200903/200903daitei97.html>
- 佐伯氏のブログ <http://saeki-sin.cocolog-nifty.com/watasinoiken/2011/03/172-2-2cd1.html>、<http://saeki-sin.cocolog-nifty.com/watasinoiken/2011/03/172-3-efa9.html>
- j-aircraft: H6K5 Mavis review <https://j-aircraft.com/hustad/h6k5_mavis_review.htm>

## 塗装・標識

- 上面と艇体の側面は濃緑色、主翼・尾翼の下面は明灰白色、艇底（チャインより下）は灰色。
  作例の塗料（GSI クレオス 16 番・35 番・58 番）と webmodelers.com のコラム、j-aircraft のレビューに合わせています。
- 主翼前縁の識別帯は黄橙色で、SDASM の真上からの写真から艇体の脇から翼端フロートの位置（約 ±10 m）までとしました。
- 日の丸：主翼上面は細い白縁つき、直径約 2.7 m、翼端から約 2 m 内側（SDASM の写真から計測）。下面は白縁なし。
  艇体は側方銃座の後ろ下（`KawanishiH6K.jpg`）で、チャインと肩の線の間に収まる直径 1.32 m（白縁つき）。
- 尾翼記号は横浜空の写真から「Y-41」（白、垂直尾翼の上半分、方向舵にまたがる）。最後の数字は写真が不鮮明で確かではありません。
- 操縦席の前の甲板に黒い防眩塗装、主翼中央部の上面に黄色い歩行帯の線（webmodelers.com のコラム）。

## 図面と資料が食い違ったところ・決めたこと

- 舷窓：ONI の側面図には側方銃座の下に丸窓が 3 つ（約 13.9・15.3・16.7 m）ありますが、添付の三面図（H6K5）には側方銃座のすぐ後ろの 1 つだけです。添付の図に合わせました。
- 前部銃塔：H6K5 の前方機銃は「操縦席のすぐ後ろの小さな銃塔」（armedconflicts、aviastar、塗装図）とする資料が多いので、操縦席の後ろ（s = 7.30 m）に置きました。機首の甲板はハッチ（係留用）のみです。
- 側方銃座：左右で前後にずれています（三面図の平面図：右舷が約 0.7 m 前）。
- 上部銃座：H6K5 では開放式の円いハッチ（SDASM の写真で白い輪に見える）。風防と 7.7 mm 機銃を付けています。
- 尾部：20 mm 九九式機銃のガラス張り銃塔。
- 艇体の断面：正面図で舷側が上に向かって内側へ傾いている（タンブルホーム）ことがわかったので、操縦席付近の肩の半幅を約 1.10 m に狭め、上面図のキャノピーの幅と合わせました。
- 全高：図面によって違います（ONI の正面図で竜骨から尾翼頂部まで約 6.7 m、日本式の側面図で約 5.7 m）。モデルは添付の三面図の側面図に合わせ、尾翼頂部は竜骨から 5.61 m（諸元の 6.27 m は運搬台車に載せた状態）。
- 主翼の上反角：数値の資料はなく、正面図に合わせて上面で約 2° としました（キットの外翼は上反角が大きすぎるという作例の指摘あり）。

## 確定できなかったこと

- プロペラ直径（図面から 3.40 m）
- 日の丸の正確な大きさ（写真からの推定）
- 舷窓の正確な数（型・時期で違う可能性）
- 尾翼記号の最後の数字
