"""大宮・熊谷・本庄早稲田・高崎・上毛高原・長岡・燕三条・新潟の駅の寸法。

x は駅の中心（tools/joetsu/builder.py の CENTER）からの下り線の距離、o は下り線から右への距離、z はレール面からの高さ (m)。
[写] 上屋・建物の範囲と屋根の色は空中写真と地図から。[資] ホームの範囲は地図（OpenStreetMap）から。高さと柱の間隔は推定。
ホームの縁の位置は tracks.json の platform（builder.py の PLATFORM）を使う。
"""
WALL = [(-1.2, .9, "wall"), (.9, 2.1, "wall"), (2.1, 5.2, "glass", (2.2, 2)), (5.2, None, "panel")]              # 窓の帯のある側壁
SNOW = [(-1.2, 2.3, "wall"), (2.3, 4.6, "glass", (1.8, 2)), (4.6, 6.2, "wall"), (6.2, 7.6, "glass", (1.8, 1)), (7.6, None, "wall")]   # 雪国の駅: 上下 2 段の窓
SCREEN = [(-1.2, 1.6, "concrete"), (1.6, 6.0, "panel")]                                                         # 防風壁

STATIONS = {
    "omiya": dict(
        name="大宮", kana="おおみや", en="Omiya", prev="上 野  Ueno", nxt="熊 谷  Kumagaya",
        roofs=[
            # [写] 線路の上をおおう屋上駐車場
            dict(kind="deck", x=(-231, 134), o=(-5.6, 56.6), z=9.0, t=1.5, cols=(5.4, 24.0, 43.4), left=WALL, right=WALL),
            *[dict(kind="canopy", x=(134, 199), o=o, z=(7.0, 6.6), mat="roofgray", cols=1) for o in ((-.6, 11.2), (16.2, 28.4), (32.8, 45.6))],
        ],
        base=dict(x=(-228, 132), left=-5.4, right=56.4, rows="shop", sign=(-60, -1)),
        stairs=(-150, -95, -40, 15, 70), waiting=(-122, 45),
    ),
    "kumagaya": dict(
        name="熊谷", kana="くまがや", en="Kumagaya", prev="大 宮  Omiya", nxt="本庄早稲田  Honjo-Waseda",
        roofs=[
            dict(kind="canopy", x=(-154, 206), o=(-15.0, -5.4), z=(7.0, 6.6), mat="roofgray", cols=1, left=SCREEN),
            dict(kind="canopy", x=(-154, 206), o=(7.2, 24.2), z=(7.1, 6.6), mat="roofgray", cols=1, right=SCREEN),
        ],
        walls=[((-206, -154), -15.0, SCREEN), ((-206, -154), 24.6, SCREEN)],
        base=dict(x=(-60, 110), left=-14.6, right=24.8, rows="shop", sign=(20, -1)),
        blocks=[dict(x=(-24, 106), o=(27, 59), z=21.0, rows="mall", sign=(40, "x"))],           # [写] 北側の駅ビル
        stairs=(-75, -15, 45, 105), waiting=(-45, 75),
    ),
    "honjo": dict(
        name="本庄早稲田", kana="ほんじょうわせだ", en="Honjo-Waseda", prev="熊 谷  Kumagaya", nxt="高 崎  Takasaki",
        roofs=[
            dict(kind="canopy", x=(-240, 165), o=(-15.0, -7.6), z=(7.0, 6.7), mat="roofwhite", cols=1, left=WALL),
            dict(kind="canopy", x=(-190, 213), o=(11.6, 18.4), z=(7.0, 6.7), mat="roofwhite", cols=1, right=WALL),
        ],
        base=dict(x=(-52, 48), left=-14.8, right=18.2, rows="glass", sign=(-2, -1)),
        blocks=[dict(x=(-12, 8), o=(18.6, 60), z=9.5, rows="glass", sign=(-2, "o"))],            # [写] 北口へ延びる建屋
        stairs=(-30, 25), waiting=(-75, 60),
    ),
    "takasaki": dict(
        name="高崎", kana="たかさき", en="Takasaki", prev="本庄早稲田  Honjo-Waseda", nxt="上毛高原  Jomo-Kogen",
        roofs=[   # [写] 青い屋根。両端は白い半透明の板
            *[dict(kind="canopy", x=x, o=o, z=(7.1, 6.6), mat=mat, cols=1) for o in ((-18.6, -4.2), (8.4, 22.6)) for x, mat in (((-128, -92), "roofwhite"), ((-92, 238), "roofblue"), ((238, 274), "roofwhite"))],
        ],
        walls=[((-206, 274), -21.0, SCREEN), ((-206, 274), 25.2, SCREEN)],
        base=dict(x=(-110, 130), left=-20.8, right=25.0, rows="shop", sign=(10, -1)),
        stairs=(-80, -25, 40, 95), waiting=(-52, 68),
    ),
    "jomo": dict(
        name="上毛高原", kana="じょうもうこうげん", en="Jomo-Kogen", prev="高 崎  Takasaki", nxt="越後湯沢  Echigo-Yuzawa",
        roofs=[dict(kind="full", x=(-222, 206), prof=[(-14.4, 8.9), (-3.0, 10.6), (7.6, 10.6), (19.8, 8.9)], mat="roofwhite", cols=(-10.6, 15.0), left=SNOW, right=SNOW)],
        base=dict(x=(-70, 66), left=-14.2, right=19.6, rows="civic", sign=(0, 1)),
        stairs=(-40, 30), waiting=(-80, 62),
    ),
    "nagaoka": dict(
        name="長岡", kana="ながおか", en="Nagaoka", prev="浦 佐  Urasa", nxt="燕三条  Tsubame-Sanjo",
        roofs=[dict(kind="full", x=(-236, 210), prof=[(-26.0, 8.6), (-13.8, 9.8), (-2.2, 11.0), (0.2, 11.0), (17.8, 8.9)], mat="roofdark", light=2, cols=(-14.4, -10.8, 14.6), left=SNOW, right=SNOW)],   # [写] 中央に明かり取りの帯
        annex=(-25.6, -13.8),
        base=dict(x=(-120, 130), left=-25.8, right=17.6, rows="shop", sign=(0, 1)),
        stairs=(-100, -40, 30, 90), waiting=(-70, 60),
    ),
    "tsubame": dict(
        name="燕三条", kana="つばめさんじょう", en="Tsubame-Sanjo", prev="長 岡  Nagaoka", nxt="新 潟  Niigata",
        roofs=[   # [写] 南の 6 割が白、北の 4 割がベージュ
            dict(kind="full", x=x, prof=[(-13.2, 8.8), (-1.0, 10.8), (8.5, 10.8), (26.8, 8.6)], mat=mat, cols=(-9.8, 15.1), left=SNOW, right=SNOW) for x, mat in (((-301, -40), "roofwhite"), ((-40, 137), "beige"))
        ],
        base=dict(x=(-80, 70), left=-13.0, right=26.6, rows="civic", sign=(0, 1)),
        stairs=(-50, 30), waiting=(-90, 70),
    ),
    "niigata": dict(
        name="新潟", kana="にいがた", en="Niigata", prev="燕三条  Tsubame-Sanjo", nxt="",
        roofs=[dict(kind="full", x=(-168, 259), prof=[(-18.6, 9.0), (-6.0, 11.4), (10.0, 11.4), (19.8, 9.2)], mat="roofgray", cols=(-5.6, 10.7), left=SNOW, right=SNOW)],
        base=dict(x=(-120, 150), left=-18.4, right=19.6, rows="glass", sign=(10, 1)),
        shed=dict(x=(-78, 92), o=(-41.5, -19.2), z=(8.6, 12.2)),                               # [写] 在来線の白い大屋根
        stairs=(-90, -30, 40, 100), waiting=(-60, 70),
    ),
}
# 1 階（高架下）の外壁: (下からの割合ではなく、地面から上への高さ m, 材質, 窓割り)。None は床版の下まで
BASE = dict(
    shop=[(0, .5, "concrete"), (.5, 3.6, "glassdark", (2.4, 1)), (3.6, 4.6, "dark"), (4.6, None, "panel")],
    glass=[(0, .4, "concrete"), (.4, 6.2, "glassdark", (1.8, 3)), (6.2, None, "wall")],
    civic=[(0, .6, "concrete"), (.6, 3.4, "glassdark", (1.8, 1)), (3.4, 4.2, "wall"), (4.2, None, "wall")],
    mall=[(0, .4, "concrete"), (.4, 4.4, "glassdark", (2.6, 1)), (4.4, 5.6, "beige"), (5.6, 7.4, "glassdark", (1.6, 1)), (7.4, 9.2, "beige"), (9.2, 11.0, "glassdark", (1.6, 1)), (11.0, None, "beige")],
)
