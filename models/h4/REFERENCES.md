# ヒューズ H-4 ハーキュリーズ（HK-1、NX37602、通称「スプルース・グース」）資料一覧

モデルの寸法・形状・窓の位置・塗装は、以下の資料を突き合わせて決めました。
画像そのものはリポジトリに含めていません（各ページの著作権・ライセンスに従ってください）。
各値の決め方は `blender/h4/spec.py` のコメントにも書いています。

モデルは**現在エバーグリーン航空宇宙博物館（オレゴン州マクミンビル）に展示されている状態**を再現しています。

## 諸元

| 項目 | 値 | 出典 |
| --- | --- | --- |
| 全幅 | 97.51 m（319 ft 11 in） | Wikipedia（英）、ASME 機械遺産パンフレット |
| 全長 | 66.65 m（218 ft 8 in。ASME は 218 ft 6 in） | 同上 |
| 全高 | 24.18 m（79 ft 4 in。ASME は 79 ft 3⅜ in） | 同上 |
| 主翼面積 | 1,062 m²（11,430 ft²）。モデルの平面形（艇体を通した値）は 1,074 m² | 同上 |
| 艇体の高さ | 30 ft（9.1 m）。モデルは図面から 9.35 m | Wikipedia（英） |
| 水平尾翼の幅 | 113 ft 6 in（34.59 m） | 資料調査時のメモ（図面の計測値は 34.9 m） |
| 発動機 | プラット・アンド・ホイットニー R-4360 ワスプ・メジャー（空冷星型 28 気筒、4 列 × 7 気筒）× 8。直径 1.397 m | Wikipedia（英）、ASME |
| プロペラ | ハミルトン・スタンダード 4 翅、直径 17 ft 2 in（5.23 m）。内側 4 基は逆ピッチ可能 | Wikipedia（英）、ASME |
| 動翼 | 補助翼・昇降舵・方向舵は羽布張り、フラップは木製 | ASME |
| 武装 | **なし**（輸送機として計画された試作機。銃座はありません） | Wikipedia（英）、ASME |

- Hughes H-4 Hercules — Wikipedia（英語） <https://en.wikipedia.org/wiki/Hughes_H-4_Hercules>
- ASME: Howard Hughes' Flying Boat "Spruce Goose" — Historic Mechanical Engineering Landmark（2002 年のパンフレット。操縦室の配置、動翼、油圧・電気系統）
  <https://www.asme.org/topics-resources/content/the-spruce-goose-is-a-wooden-wonder>
- 米国国家歴史登録財（NRHP）の登録書類（オレゴン州、Hughes Flying Boat）
- Evergreen Aviation & Space Museum: One of seven H-4 Hercules concepts <https://www.evergreenmuseum.org/2023/08/14/one-of-seven-h-4-hercules-concepts/>
- FLYING Magazine: Inside the Spruce Goose <https://www.flyingmag.com/inside-the-spruce-goose/>
- AOPA: Spruce Goose dominates Oregon museum <https://www.aopa.org/news-and-media/all-news/2016/december/01/spruce-goose-dominates-oregon-museum>
- aerocorner: Hughes H-4 Hercules <https://aerocorner.com/aircraft/hughes-h-4-hercules-spruce-goose/>

## 図面（三面図）

| 資料 | 使い方 |
| --- | --- |
| aviastar.org の三面図 <https://www.aviastar.org/air/usa/hughes_h-4.php>（12.33 px/m） | 主資料。側面・平面・正面の線の画素を 1 か所ずつ読み取り、竜骨線・チャイン線・上面線・半幅・主翼と尾翼の平面形・垂直尾翼の輪郭・エンジンとフロートの位置を数値にしました。図面の全高が諸元より少し大きいので、垂直尾翼の高さは頂部が 24.18 m になるように縮めています |
| the-blueprints.com: Hughes H-4 / HFB-1 Hercules <https://the-blueprints.com/blueprints/modernplanes/modern-h/35672/view/hughes_h-4_hfb-1_hercules_usa_1947> | 全体形の照合 |
| Outerzone: Spruce Goose（オズ 12683、エンジン 8 基のスケール RC 機） <https://outerzone.co.uk/plan_details.asp?ID=12683> | 側面形・平面形の照合 |
| Outerzone: Hughes H-4 Hercules（オズ 16354、16 in のゴム動力機） <https://outerzone.co.uk/plan_details.asp?ID=16354> | 側面形・平面形の照合 |

完成したモデルは、側面・平面・正面の 3 方向でシルエットを描いて aviastar の三面図に重ね、ずれを確認しています
（艇体・操縦室・主翼・ナセル・水平尾翼・垂直尾翼・フロート）。

## 写真

主に Wikimedia Commons のカテゴリ
[Hughes H-4 Hercules](https://commons.wikimedia.org/wiki/Category:Hughes_H-4_Hercules)
（[エバーグリーン](https://commons.wikimedia.org/wiki/Category:Hughes_H-4_Hercules_at_Evergreen_Aviation_%26_Space_Museum)・
[ロングビーチ](https://commons.wikimedia.org/wiki/Category:Hughes_H-4_Hercules_in_Long_Beach)・
[機内](https://commons.wikimedia.org/wiki/Category:Interior_of_Hughes_H-4_Hercules)）の写真を使いました。
窓・扉の位置は、位置のわかっている点（風防の下端、艇首、主翼付け根の前縁）を使って写真の遠近を合わせ、艇体上の座標に直しています。

| 写真（Commons のファイル名） | 主に使ったところ |
| --- | --- |
| `Hughes_H-4_Hercules_LNose_EASM_4Feb2010_(14404436900).jpg`、`…_LSideFront_EASM_4Feb2010_(14404442538).jpg`、`…_LNose_Looking_Forward_EASM_4Feb2010_(14404436990).jpg` | 左舷：操縦室の窓の帯（14 枚、4 群）、操縦室の風防と側面の窓、艇首の扉 |
| `Hughes_H-4_Hercules_RNose_EASM_4Feb2010_(14404459759).jpg`、`…_RFront_EASM_4Feb2010_(14590353622).jpg`、`…_RFrontHatch_EASM_4Feb2010_(14568057596).jpg` | 右舷：斜めの細長い窓、操縦室の側面の窓、屋根の観測ハッチ |
| `Hughes_H-4_Hercules_Under_Nose_EASM_4Feb2010_(14587788251).jpg`、`…_BelowLNose_EASM_4Feb2010_(14590391232).jpg` | 艇首の下面の形、係留用の穴（ホース） |
| `Hughes_H-4_Hercules_Entry_Door_(6586538161)_(2).jpg`、`Port_hatch_9481.jpg` | 艇首の扉（前の扉板と丸窓、後ろの開口） |
| `Hughes_H-4_Hercules_BelowLPontoon_EASM_4Feb2010_(14404620717).jpg`、`…_underLWingtip_EASM_4Feb2010_(14568059336).jpg` | 翼端フロートと 1 本支柱 |
| `Hughes_H-4_Hercules_RWing_Flap_Hinges_EASM_4Feb2010_(14568058326).jpg` | フラップの外部ヒンジのフェアリング（片側 6 か所） |
| `Hughes_H-4_Hercules_From_Top_Hatch_REngines_EASM_4Feb2010_(14404479928).jpg`、`…_DownLWing_EASM_4Feb2010_(14404479588).jpg` | 主翼の上面、ナセルとカウルフラップ |
| `Hughes_H-4_Hercules_LRear_EASM_4Feb2010_(14611170633).jpg` | 尾翼記号 NX37602 の位置と大きさ（垂直尾翼の前寄り、方向舵の手前、文字の高さ約 0.75 m） |
| `Side_view_of_Spruce_Goose.jpg`、`WWII_Hughes_H-4_Hercules.jpg`（ロングビーチのドーム） | 右舷：舷窓の列（7 個）、主翼付け根の下の丸い開口 2 個、ナセル下の長いフェアリング |
| `Spruce_Goose_angel_shot_from_front.jpg`、`Spruce_Goose_nose.jpg`、`Spruce_goose_nose_and_engines.jpg` | 正面から見た艇体の断面、操縦室、エンジンの高さ |
| `HK-1_Spruce_Goose_cockpit_stairway.jpg` | 操縦室へ上がるらせん階段、機内の木製の円框と内張り |
| `Hughes_H-4_Hercules_(HK-1)_AN0070310.jpg` ほか（AN0075477、AN0077111、AN0077667、AN0340897）、`Starboard_side_9556.jpg`、`Wing_of_Spruce_Goose.jpg` | 全体形・主翼・尾翼の照合 |

## 部品分けと銃座について

H-4 は兵員・物資の輸送用に計画された機体で、**武装（銃座）はありません**。
依頼の「銃座」にあたる部品は作らず、代わりに次の部分を別部品にしています。

- 操縦室（艇首の上のこぶ）：本体 `Cab`、V 字の風防 4 枚・側面の窓・屋根近くの小窓のガラス、ワイパー
- 屋根の観測ハッチ `ObsHatch`（側面と前面の窓）
- 窓ガラス（左舷の窓の帯 14 枚と窓枠、右舷の斜めの窓、舷窓 14 個、扉の丸窓）
- 動翼：補助翼・フラップ・昇降舵・方向舵と、それぞれのトリムタブ（蝶番線に原点）
- エンジン 8 基：ナセル、カウリング、カウルフラップ、28 気筒のシリンダー、排気管、スピナー、4 翅プロペラ
- 操縦室の内装（ASME のパンフレットの配置）：正副操縦席・操縦輪・計器板・スロットル、右舷の機関士席、左舷の無線士・記録係・ひずみ計の台・副機関士席、右舷後ろのプロペラ試験台、休憩席、らせん階段、観測ハッチへのはしご、木製の円框

## 図面と資料が食い違ったところ・決めたこと

- **全高**：aviastar の側面図は尾翼の頂部が諸元より約 0.4 m 高いので、垂直尾翼の高さ方向だけ縮めて 24.18 m に合わせました。
- **水平尾翼の幅**：図面からは 34.9 m ですが、諸元の 113 ft 6 in（34.59 m）に合わせて幅方向に 0.9 % 縮めました。
- **艇体の高さ・幅**：図面から高さ 9.35 m・最大幅 7.74 m。諸元の「30 ft（9.1 m）」とは 0.2 m 違いますが、図面に合わせています。
- **主翼**：前縁 5.5° 後退・後縁 5.5° 前進の直線テーパー、翼厚比は付け根 18 % → 翼端 10 %、上反角は正面図から翼弦面で約 2.7°。翼型（NACA 230 系に似た形）と取付角（付け根 3° → 翼端 1°）は資料がなく、推定です。
- **左舷の窓の帯**：エバーグリーンの写真に合わせました（2 枚・4 枚・大窓 + 4 枚・大窓 + 2 枚の 4 群）。1947 年の写真とは窓の並びが違って見えるので、時期によって違う可能性があります。
- **塗装**：展示機の写真から、全体を明るい灰色の 1 色としました。1947 年当時の色は確かめられませんでした。尾翼記号 NX37602 は黒で両側に入れています。
- **エンジンの高さ**：正面図から、内側から外側へ 8.10 → 9.00 m（主翼の上反角に沿う）。
- **操縦室の内装**：配置は ASME のパンフレットの説明（右舷に機関士席、左舷に無線士・飛行試験の温度記録係・ひずみ計の校正台、左舷後ろに副機関士席、右舷後ろにプロペラ試験装置、休憩用の椅子）に合わせました。計器の数と並びは推定です。
  左舷は窓の帯が壁を占めるので、計器は机の上の低い台に置いています。

## 確定できなかったこと

- 翼型と取付角
- 左舷の窓の帯の正確な寸法（写真の遠近から推定）と、時期による違い
- 1947 年当時の塗装の色
- 計器板の計器の数と配置
- 機内（貨物室）の構造の細部（モデルでは操縦室だけを作り、貨物室は作っていません）
