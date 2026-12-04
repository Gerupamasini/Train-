# 鉄道車両 3D モデル（Blender）

Blender のスクリプトで組み立てる鉄道車両の 3D モデルです。
1 形式ずつ、先頭車 1 両を高精細に作ります。

| 形式 | 状態 |
| --- | --- |
| JR 東日本 キハ 101 形（左沢線 FRUITS LINER） | 完成 |
| 新幹線 / 路面電車 / 蒸気機関車 | 予定 |

## キハ 101 形

### 出力ファイル（`models/kiha101/`）

| ファイル | 内容 |
| --- | --- |
| `kiha101.blend` | 編集用マスター。Cycles 用のマテリアル、手続き型の汚れ表現、表示用の線路・空・カメラが入っています |
| `textures/` | 塗装アトラス（8192²、塗装ごと）と小物テクスチャ |
| `game/kiha101_<塗装>.glb` | ゲーム・Web 用 LOD0。塗装 1 種につき 1 ファイル。汚れ込みのベースカラー、ラフネス、AO をベイク済み |
| `game/kiha101_<塗装>_lod1.glb` | 外装のみの軽量版 |
| `game/kiha101.fbx` | FBX（標準塗装、テクスチャ埋め込み） |
| `print/kiha101_1-80_*.stl` / `kiha101_1-150_*.stl` | 3D プリント用（mm 単位）。車体シェル、床板、台車枠 |
| `renders/` | プレビュー画像 |
| `../library/kiha101_parts.blend` | 部品ライブラリ（全部品を 1 つずつ、アセットとして収録） |
| `../library/parts.md` | 部品の一覧（大きさ・使用数・配置先のオブジェクト名） |

### 塗装の切り替え

`kiha101.blend` を開いたら、**Scene プロパティ → Custom Properties** の値を変えます。

- `livery`
  - 0: 左沢線 FRUITS LINER（実車・現行）
  - 1: キハ 100 系 標準色（if）
  - 2: キハ 100 系 ブラック顔・登場時風（if）
- `weathering`: 汚れの量。0 = 工場から出たばかりの新品、1 = 標準

glb は塗装ごとに別ファイルです。

### 部品の構成

`kiha101.blend` では、部品がすべて別々のオブジェクトになっています（約 300 個）。
部品は次のコレクションに分かれていて、すべて空オブジェクト `KiHa101` の子です。

| コレクション | 主な部品 |
| --- | --- |
| `KiHa101_Body` | 車体シェル（中央帯を含む） |
| `KiHa101_Windows` | 窓枠（`*_Frame`）、ガラス（`*_Glass`）、内枠（`*_Sash`）。ガラスと内枠は窓枠の子 |
| `KiHa101_Doors` | 客用扉・乗務員扉（ガラス・ゴムは扉の子）、戸当たりゴム、貫通扉、渡り板 |
| `KiHa101_Front` | 幌枠、前照灯、尾灯、行先表示、ワイパー、手すり・足掛け、スカート、連結器、ブレーキホース |
| `KiHa101_Side` | 水切り、扉上の水切り、車側灯、ドアボタン、側面行先表示、手すり、乗務員用ステップ |
| `KiHa101_Roof` | クーラー（`AC_Unit`）、放熱器カバー（`FanBox`）、排気筒、列車無線アンテナ、GPS アンテナ、点検蓋 |
| `KiHa101_Underfloor` | 台枠、配管、エンジン、変速機、推進軸、消音器、燃料タンク、空気溜め、各種機器箱、ラジエーター、警笛 |
| `KiHa101_Bogies` | 台車枠（空気ばね・軸箱・ブレーキ・排障器などは台車枠の子）、輪軸（車軸中心で回転） |
| `KiHa101_Interior` | 床、ロングシート、袖仕切り、つり革、荷棚、照明、吹出口、中吊り広告、運転台、運賃箱 |

- **名前のつけ方**: `部品名[_詳細][_L|_R][_B|_A]`
  - `_L` / `_R`: 車体の +Y 側 / −Y 側
  - `_B` / `_A`: B 端（+X、標準の進行方向の先頭）/ A 端
- **原点**: 部品ごとに取り付け位置にあります。屋根上機器は屋根面、前面部品は前面、床下機器は吊り下げ面の上端中央です。
- **メッシュの共有**: 同じ形の部品はメッシュを共有しています（Blender のリンク複製、Alt+D と同じ）。
  - 1 つを編集すると全部に反映されます。
  - 反対側の端の部品は、車体中心で 180° 回した同じメッシュです。
  - 別々に編集したいときは、Object → Relations → Make Single User を使います。
- **カスタムプロパティ**: 各オブジェクトに `part`（部品の種類）、`category`、`train`、`end` が入っています。

### 部品の再利用

**Blender で使う**

1. 編集 → プリファレンス → ファイルパス → アセットライブラリに `models/library` を追加します。
2. アセットブラウザに「Train/Roof」「Train/Front」などのカタログ別に部品が並びます。
3. ドラッグで配置できます。
   - プレビュー画像は入っていません。アセットを右クリック → プレビューを生成 で作れます。

**スクリプトで作る（別形式の車両）**

部品は `blender/lib/parts/` の関数で、寸法を引数にして作れます。

| モジュール | 主な関数 |
| --- | --- |
| `roof.py` | `ac_unit`, `fan_box`, `roof_box`, `exhaust_stack`, `radio_antenna`, `gps_antenna` |
| `front.py` | `gangway_frame`, `gangway_door`, `headlight_pair`, `tail_light`, `dest_led`, `wiper`, `handhold`, `skirt`, `tightlock_coupler`, `electric_coupler`, `air_hose` |
| `side.py` | `rain_gutter`, `door_drip`, `door_lamp`, `door_buttons`, `side_dest`, `grab_handle`, `crew_step` |
| `glazing.py` | `gasket`（窓枠）, `glass`, `sash`, `door_leaf`, `door_seal` |
| `underfloor.py` | `equip_box`, `diesel_engine`, `hydraulic_transmission`, `propeller_shaft`, `fuel_tank`, `air_tank`, `radiator`, `underframe`, `pipe_bundle` |
| `bogie.py` | `frame`, `air_spring`, `axle_box`, `brake_unit`, `final_drive`, `life_guards`, `wheelset` |
| `interior.py` | `long_seat`, `side_partition`, `strap_rail`, `luggage_rack`, `light_unit`, `driver_desk`, `driver_seat`, `fare_box` |

例: 屋根に長さ 2.4 m のクーラーを置く

```python
from lib import parts
from lib.parts import roof

M = parts.Mats()     # 未定義の材質は既定色で自動生成
ob = parts.make("AC_Unit", roof.ac_unit(coll, M, length=2.4), coll, parts.at((4.0, 0.0, 3.62)))
```

### 先頭部の形状（写真照合）

複数の実車写真にカメラを合わせ（ピンホールモデルの最小二乗フィット）、レンダー画像の輪郭を写真に重ねて確認しながら調整しました。

- **中央の帯（貫通路と前照灯）**
  - 幅 1.0 m。前面の窓パネルより 0.12 m 張り出しています。
  - 貫通路枠の下端（高さ 1.13 m）から屋根まで途切れずに続きます。
  - 屋根につながる上端の丸みは R 0.11 です。
- **屋根の角の面**
  - 側面は高さ 3.28 m まで垂直に立ち上がり、そこで角が立った稜線（R 0.025）になります。
  - その上に約 49° の平らな肩の斜面があり、(1.30 m, 3.47 m) で緩いカーブの屋根につながります。
- **前面上部の丸み（フード）**
  - 窓パネル上部の丸みは縦 0.20 m × 奥行 0.28 m のやや楕円形です。
  - 前から見ると、外側上の角は大きな R で丸く見えます。
- **前面の左右の角**
  - 側面から前面への角は、奥行 0.20 m、幅 0.045 m の平らな面取りです。
  - 両側の稜線はシャープです（R 0.012）。
- **前面窓**
  - 角の丸みがほとんどない四角い開口（R 0.012）で、黒い枠の幅は 45 mm です。
  - 大きさは幅 0.875 m（|y| = 0.525〜1.40 m）、高さ 2.02〜3.15 m です。
- **側面の窓・扉は角を丸くしています**（扉 R 0.035、乗務員室窓 R 0.09 など）。
- **側面上部の水切り**
  - 肩の稜線の直下に、L 字断面の短い水切りがあります。
  - 車端の扉の上だけにあり、全長にわたってはいません。

### ビルド方法

`pip install bpy` で Blender を Python モジュールとして入れて使います（Blender 5.x / Python 3.13）。

```bash
python3 blender/kiha101/export.py -- --out models/kiha101
```

モデルを組み立てて `kiha101.blend` を保存し、部品ライブラリと glb / fbx / stl も書き出します。

```bash
python3 blender/kiha101/render.py
```

`renders/` にプレビュー画像を描きます。表示用の線路・カメラを `kiha101.blend` に追加して保存し直します。

主なソース（`blender/kiha101/`）:

- `spec.py`: 寸法、断面形状、端部の丸み・面取り
- `car.py`: 部品の配置・命名・メッシュ共有
- `body.py`: 車体シェル、開口、中央帯、窓・扉の配置
- `details.py`: 前面・側面・屋根の部品の配置
- `livery.py`: 塗装アトラス
- `materials.py`: シェーダー
- `uvmap.py`: UV
- `bogie.py`、`underfloor.py`、`interior.py`: 台車、床下機器、車内の配置
- `export.py`: ゲーム・プリント用の書き出し、部品ライブラリ

形式によらない部品の形は `blender/lib/parts/` にあります（上の表）。
- `render.py`、`scene.py`: プレビューのレンダー

### 3D プリントについて

- 車体シェルは底が開いていて、壁の厚さは 1 mm 以上です。
- 窓は抜いてあるので、透明板を裏から貼れます。
- 扉の輪郭は溝で表現しています。
- 床板には台車取付用のボス（M2 / 1.6 mm タッピング用の穴）があります。
- 車輪は市販品を使う前提です（1/80 でφ10.75 mm 相当）。

### 注意

- JR のロゴは再現していません。左沢線のマークは簡略化したものです。
- 寸法は公開されている諸元と写真からの推定です。
- 空の HDRI は Poly Haven の「Kloofendal 48d Partly Cloudy (Pure Sky)」（CC0）です。
