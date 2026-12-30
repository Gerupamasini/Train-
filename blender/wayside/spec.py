"""沿線設備（高架橋・架線柱・駅・トンネル・車止めと標識）の寸法・位置・色。

長さはすべてメートル。x = 線路の方向、y = 左が正。z の 0 は部品ごとに違う（下の注を見る）。
線形に沿って曲げる部品は、x = 0 から始まり、長さが MODULE ちょうどになるように作る。

  [規] 資料で確認した規格の値。印のない値はすべて推定（一般的な値、または見た目から決めた値）
出典は models/wayside/REFERENCES.md。
"""
MODULE = 2.5
PAIR = 4.3                        # [規] 複線の軌道中心間隔（新幹線）。シミュレーターの値と合わせる

VARIANTS = {
    "viaduct": "高架橋（ラーメン高架橋）",
    "catenary": "架線柱（可動ブラケット）",
    "station": "駅（ホーム・上屋・駅名標）",
    "tunnel": "トンネル（覆工・坑門）",
    "misc": "車止め・標識",
}

# ---- 高架橋。z = 0 は床版の上面（＝軌道の施工基面）。左半分だけ作り、右は裏返して使う ----
DECK = dict(edge=3.45, slab=.30, tip=.20, parapet_t=.18, parapet_h=1.30, beam_y=1.55, beam_w=.75, beam_h=1.00, walk=.12)
PIER = dict(col=.80, pitch=10.0, cap_h=.90, cap_w=.70, footing=(2.2, 2.2, .6))

# 川や谷を渡る長い径間: 箱桁と壁の橋脚（どちらも 1 線の左半分）
GIRDER = dict(top=1.55, bottom=1.20, h=2.30, pitch=40.0)
WALL = dict(y=2.30, x=1.05, head_y=3.10, head_h=1.30, head_x=1.35)

# ---- 架線柱。z = 0 はレール上面、y = 0 は軌道中心。柱は左 ----
MAST = dict(y=2.95, r=.160, top=7.60, foot=-.62, contact=5.00, messenger=5.95, stagger=.20, reach=2.62)

# 門形: 3 線以上をまたぐ梁（三角トラス）と柱、梁から吊る腕。梁は 1 m 分を横へ並べる
GANTRY = dict(r=.19, top=8.05, foot=-.62, beam=(7.45, 7.95), half=.26, drop_y=1.95)

# ---- ホーム。z = 0 はホームの上面、y = 0 は縁端。+y が奥 ----
PLATFORM = dict(w=4.6, coping=.60, nose=.10, tactile=(.80, 1.10), line=(.045, .135), wall=1.75, fence_h=1.15)
CANOPY = dict(L=10.0, y0=.55, y1=4.35, col_y=2.75, h=3.10, rise=.38, col=.20)

# ---- トンネル。z = 0 はレール上面。単線は左右対称、複線は PAIR/2 だけ内側が中心 ----
TUNNEL = dict(single_w=2.75, pair_w=4.90, spring=2.60, single_top=6.30, pair_top=7.10, invert=-.66, wall=.55, portal_side=2.6, portal_up=1.7,
              wing=4.2, wing_t=.40, wing_z=(1.6, 5.6))  # 翼壁: 長さ、厚さ、先端と付け根の高さ

# ---- 車止め・標識 ----
STOP = dict(h=1.05, beam=(.24, 2.30, .26))
SIGN = dict(h=2.4, w=.62)

C = dict(steel=(150, 156, 158), dark=(62, 66, 70), insulator=(196, 186, 168), copper=(92, 74, 58), roof=(176, 184, 188), white=(236, 236, 232),
         asphalt=(98, 98, 96), bench=(38, 98, 150), red=(186, 34, 30), wood=(104, 82, 62), rail=(84, 66, 54), lamp=(255, 246, 226), green=(24, 110, 66))
