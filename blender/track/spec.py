"""線路キット（狭軌・標準軌バラスト・標準軌スラブ）の寸法・位置・色。

長さはすべてメートル。x = 線路の方向、y = 左が正、z = レール上面が 0。
シミュレーター（site/sim/）は、このキットの部品を線形に沿って曲げて並べる。
そのため、並べる部品は x = 0 から始まり、長さがちょうど MODULE（まくらぎ 2 本分）になるように作る。

  [規] 資料で確認した規格の値   [推] 一次資料で確認していない一般的な値、または見た目から決めた値
出典は models/track/REFERENCES.md。
"""

VARIANTS = {
    "narrow": dict(name="狭軌 1,067 mm・50 kgN レール・PC まくらぎ", gauge=1.067, rail="50N", bed="ballast", sleeper="pc3",
                   pitch=0.600, plate=False),
    "standard": dict(name="標準軌 1,435 mm・60 kg レール・PC まくらぎ", gauge=1.435, rail="60", bed="ballast", sleeper="pc3h",
                     pitch=0.580, plate=False),
    "slab": dict(name="標準軌 1,435 mm・60 kg レール・スラブ軌道", gauge=1.435, rail="60", bed="slab", sleeper=None,
                 pitch=0.625, plate=True),
}
PER_MODULE = 2                     # 1 モジュール = まくらぎ（締結装置）2 本分
DISPLAY_MODULES = 8                # 表示用に並べる数

# ---- レール断面 [規] JIS E 1101（高さ、底部幅、頭部幅、腹部厚） ----
RAILS = {
    "50N": dict(h=0.153, foot=0.127, head=0.065, web=0.015, head_h=0.049, foot_edge=0.011, foot_h=0.030),
    "60": dict(h=0.174, foot=0.145, head=0.065, web=0.0165, head_h=0.049, foot_edge=0.012, foot_h=0.0315),
}
TREAD = 0.021                      # [推] 車輪で磨かれて光る帯の半幅
PAD = 0.010                        # [推] 軌道パッドの厚さ

# ---- PC まくらぎ: 長さ、底面の幅、上面の幅、レール座面の高さ、中央の高さ [推] ----
SLEEPERS = {
    "pc3": dict(L=2.000, wb=0.240, wt=0.165, h_seat=0.174, h_mid=0.166, h_end=0.172),
    "pc3h": dict(L=2.400, wb=0.300, wt=0.190, h_seat=0.220, h_mid=0.210, h_end=0.218),
}
# ---- 分岐器用の合成まくらぎ（長さ 1 m の素材。シミュレーターで横に伸ばす） ----
TURNOUT_SLEEPER = dict(w=0.230, h=0.160)

# ---- 道床 [推] ----
BALLAST = {
    "narrow": dict(top=1.40, drop=0.026, depth=0.25, slope=1.6),
    "standard": dict(top=1.70, drop=0.026, depth=0.28, slope=1.7),
}
STONE_TILE = 1.2                   # 砕石テクスチャ 1 枚の一辺 (m)
STONE_PX = 1024
STONE_SIZE = (0.020, 0.062)        # [推] 道床バラストの粒径

# ---- スラブ軌道 [推] A 形軌道スラブに近い寸法（構成と突起の位置は資料で確認） ----
SLAB = dict(L=5.000, gap=0.050, w=2.340, t=0.190, mortar=0.050, stopper_r=0.200, stopper_h=0.220, base_w=2.900, base_t=0.180)

# ---- 継目板（狭軌の 25 m 定尺レールの継目） ----
FISH = dict(L=0.560, bolts=4, pitch=0.130)

# ---- 色 (sRGB) ----
C = dict(rust=(88, 67, 54), rust_foot=(76, 60, 50), tread=(196, 198, 200), concrete=(158, 154, 146), slab=(168, 166, 160), mortar=(120, 120, 118),
         clip=(72, 62, 56), bolt=(92, 78, 66), pad=(38, 38, 40), synthetic=(122, 98, 66), plate=(78, 66, 58), box=(118, 122, 120), rod=(120, 116, 110))
