"""沿線の樹木（スギ・広葉樹・草むら）の寸法と色。

長さはメートル。z = 0 が地面。葉は、枝先の絵を貼った板（カード）を枝の向きに並べて作る。
形は実在の 1 本を写したものではなく、樹形の特徴（スギは細い円すい形、コナラ・ケヤキは丸い樹冠）を再現した推定。
"""
VARIANTS = {"sugi": "スギ", "broadleaf": "広葉樹（コナラふう）", "grass": "草むら"}
SUGI = dict(h=17.0, trunk_r=.24, crown_z=2.6, crown_r=2.45, whorls=36, cards=6, seed=31)
BROAD = dict(h=11.0, trunk_r=.22, crown_z=2.7, crown_r=4.2, clusters=135, card=2.1, seed=12)
GRASS = dict(h=.62, w=1.05, cards=5, seed=5)
C = dict(bark_sugi=(98, 74, 58), bark_broad=(92, 84, 74), sugi=(58, 84, 44), sugi_tip=(92, 118, 60), broad=(78, 112, 46), broad_tip=(132, 158, 74), grass=(104, 128, 58), grass_dry=(168, 156, 96))
