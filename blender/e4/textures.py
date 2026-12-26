"""E4 系の小さな画像をコードで描く（numpy + Pillow）。

  mark        ロゴ、車号、グリーン車マーク、案内表示などの透過画像
  led*        行先・座席・号車の表示器（実物と同じドット表示）
  seat_*      モケット（2 階グリーン車、1 階普通車）
  grime       塗装に掛けるグレースケールの汚れと影

トキと「Max」の形は写真の輪郭を読み取った点（写真の画素の座標）で、ベクトルとして描く。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

import spec as S

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (3840, 1864)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "birds": (0, 0, 2600, 1330), "label_r": (0, 1340, 1810, 256), "label_l": (0, 1604, 1810, 256),
    "max": (0, 0, 2580, 1790),
    "nosmoke": (2620, 150, 200, 200), "unit": (2840, 150, 300, 200), "unit2": (3160, 150, 300, 200),
    "green": (2620, 370, 300, 300), "floors": (2940, 370, 520, 390), "jr": (3480, 370, 300, 150),
    "plate_a": (2620, 780, 420, 200), "plate_b": (3060, 780, 420, 200), "jack": (2620, 1000, 160, 120),
    **{f"number{n}": (2620 + 604 * ((n - 1) % 2), 1140 + 84 * ((n - 1) // 2), 600, 78) for n in range(1, 17)},
}
SS = 2                                                      # 縮小前の倍率

PINK, PALE, MAUVE = (238, 144, 158), (250, 214, 220), (176, 108, 122)
RED, NAVY, INK = (222, 16, 24), (14, 24, 72), (18, 18, 24)
PAPER = (246, 247, 248)

# ---- トキ（右側面の写真を読み取った点） ------------------------------------------------
BIRD_ORG, BIRD_K = (205.0, 82.0), 2.0
A_WING = [(303, 678), (295, 665), (288, 645), (285, 610), (286, 580), (285, 545), (280, 520), (271, 498)]
A_TIPS = [(271, 498), (262, 478), (258, 462), (281, 462), (268, 445), (262, 432), (290, 442), (279, 424), (276, 407), (298, 421), (289, 404), (288, 388),
          (316, 412), (306, 394), (303, 377), (322, 390), (339, 411), (336, 395), (337, 384), (346, 392), (352, 398), (368, 412)]
A_FRONT = [(368, 412), (385, 430), (400, 447), (412, 475), (421, 503), (426, 535), (425, 565), (423, 590), (428, 620), (437, 640), (450, 649)]
A_NECK = [(450, 649), (470, 660), (490, 667), (510, 668), (524, 663), (538, 662)]
A_BELLY = [(566, 687), (548, 690), (530, 692), (500, 696), (470, 697), (455, 700), (430, 712), (400, 722), (370, 728), (340, 729), (310, 727), (283, 722), (262, 726), (240, 733), (222, 737), (213, 727)]
A_TAIL = [(213, 727), (224, 714), (245, 705), (270, 695), (303, 681)]
A_HULL = [(258, 490), (256, 462), (260, 436), (270, 415), (281, 395), (295, 380), (310, 374), (326, 376), (340, 384), (352, 397)]
A_REAR = [(352, 397), (362, 398), (362, 385), (366, 374), (377, 380), (388, 398), (386, 372), (392, 355), (401, 366), (406, 384), (407, 358), (415, 341), (421, 352), (428, 383), (428, 352), (434, 338),
          (443, 352), (452, 396), (455, 376), (466, 362), (470, 400), (473, 450), (471, 505), (461, 550), (448, 582), (443, 612), (444, 635), (449, 649), (420, 620), (420, 500), (380, 430)]
A_REAR_HULL = [(362, 388), (366, 373), (382, 357), (400, 344), (415, 337), (432, 336), (450, 343), (462, 354), (467, 364), (452, 398), (380, 410)]
A_RED = [(538, 662), (550, 664), (560, 670), (566, 678), (566, 687), (552, 690), (540, 686), (534, 677), (534, 667)]
A_BEAK = [(563, 672), (585, 678), (610, 687), (628, 697), (643, 711), (634, 707), (618, 699), (595, 692), (566, 687)]

B_TOP = [(500, 356), (512, 350), (545, 346), (600, 331), (650, 316), (700, 300), (720, 295), (740, 294), (757, 297), (770, 303)]
B_BACK = [(770, 303), (779, 311), (790, 325), (802, 335), (815, 340), (830, 342), (845, 338), (858, 335), (872, 334)]
B_NECK = [(892, 363), (880, 366), (862, 371), (830, 373), (800, 370), (780, 366), (762, 371), (747, 379)]
B_FRONT = [(747, 379), (750, 395), (757, 412), (768, 435), (777, 455), (783, 480), (788, 520), (792, 560), (795, 600), (796, 627)]
B_TIPS = [(796, 627), (786, 616), (785, 650), (788, 705), (775, 690), (764, 646), (762, 685), (755, 718), (745, 690), (740, 650), (735, 685), (722, 713), (712, 690), (715, 637), (703, 665), (692, 690)]
B_REAR = [(692, 690), (684, 675), (675, 655), (666, 625), (660, 600), (652, 565), (640, 535), (620, 500), (600, 470), (585, 435), (573, 400), (566, 375)]
B_TAIL = [(566, 375), (550, 372), (530, 371), (511, 371), (510, 365), (513, 357), (500, 356)]
B_HULL = [(686, 684), (698, 702), (720, 715), (745, 721), (765, 720), (780, 714), (789, 705), (791, 680), (798, 635), (796, 610), (740, 600), (690, 620)]
B_WING2 = [(747, 379), (762, 370), (780, 365), (800, 369), (830, 372), (850, 373), (860, 400), (872, 425), (880, 456), (862, 432), (866, 465), (849, 435), (848, 476), (830, 438), (822, 471), (805, 428), (790, 455),
           (778, 430), (765, 407), (752, 400)]
B_HULL2 = [(752, 400), (764, 404), (773, 418), (778, 432), (792, 459), (806, 464), (822, 474), (842, 479), (862, 475), (881, 462), (878, 440), (860, 410), (780, 390)]
B_SHADE = [(770, 303), (795, 317), (831, 341), (815, 340), (802, 335), (790, 325)]
B_RED = [(872, 334), (882, 335), (891, 341), (896, 349), (893, 362), (880, 366), (868, 361), (861, 350), (864, 339)]
B_BEAK = [(895, 346), (920, 356), (945, 368), (966, 384), (981, 405), (971, 399), (955, 385), (935, 374), (912, 366), (891, 362)]

C_TAIL = [(881, 632), (890, 619), (903, 609), (950, 594), (1000, 577), (1013, 571)]
C_REAR = [(1013, 571), (1000, 547), (992, 520), (990, 495), (993, 465), (1000, 435), (1012, 405), (1030, 370), (1050, 335), (1065, 305), (1074, 280), (1078, 255), (1078, 235), (1083, 222), (1097, 213)]
C_TIPS = [(1097, 213), (1091, 195), (1096, 170), (1110, 175), (1128, 193), (1121, 165), (1128, 137), (1142, 150), (1157, 174), (1156, 140), (1168, 112), (1179, 125), (1184, 157), (1189, 120), (1200, 94),
          (1207, 104), (1215, 157), (1219, 118), (1228, 92), (1238, 107), (1248, 181), (1254, 150), (1268, 128)]
C_FRONT = [(1272, 132), (1273, 200), (1274, 250), (1270, 310), (1262, 350), (1248, 395), (1228, 435), (1218, 470), (1214, 510), (1216, 533), (1221, 543)]
C_NECK = [(1221, 543), (1240, 558), (1265, 572), (1290, 579), (1306, 577), (1323, 571), (1342, 571)]
C_BELLY = [(1352, 613), (1320, 615), (1290, 617), (1260, 617), (1235, 613), (1215, 617), (1180, 632), (1140, 642), (1095, 647), (1050, 645), (1000, 638), (970, 633), (940, 637), (900, 647), (889, 644), (881, 632)]
C_HULL = [(1077, 237), (1081, 207), (1088, 184), (1096, 168), (1128, 136), (1168, 110), (1195, 93), (1215, 87), (1235, 92), (1255, 106), (1270, 126), (1273, 140), (1250, 220), (1100, 260)]
C_INNER = [(1190, 335), (1168, 346), (1140, 370), (1115, 400), (1100, 430), (1091, 470), (1094, 505), (1075, 540), (1045, 560), (1013, 571), (1100, 640), (1230, 600), (1216, 533), (1230, 430), (1262, 350)]
C_RED = [(1342, 571), (1356, 575), (1373, 588), (1382, 600), (1380, 611), (1360, 613), (1345, 606), (1337, 592), (1337, 580)]
C_BEAK = [(1373, 588), (1400, 596), (1430, 607), (1460, 622), (1480, 639), (1491, 653), (1478, 647), (1455, 634), (1420, 621), (1395, 614), (1380, 611)]

# ---- 朱鷺色のときの「Max」と台紙 ----------------------------------------------------------
LAB_ORG, LAB_K = (608.0, 675.0), 2.0
PLATE = [(780, 760), (795, 713), (1075, 713), (1079, 724), (1205, 724), (1216, 681), (1343, 681), (1338, 711), (1501, 713), (1486, 796), (616, 793), (616, 762)]
PLATE_L = [(613, 796), (638, 681), (777, 681), (772, 711), (1346, 711), (1359, 760), (1510, 762), (1510, 796)]
MAX_M = [(1219, 682), (1235, 682), (1257, 757), (1312, 682), (1329, 682), (1306, 790), (1284, 790), (1301, 713), (1247, 792), (1240, 792), (1222, 719), (1203, 790), (1190, 790)]
MAX_A = [(1328, 733), (1330, 721), (1345, 714), (1366, 713), (1384, 718), (1389, 731), (1386, 750), (1378, 777), (1388, 786), (1384, 791), (1369, 791), (1365, 781), (1352, 789), (1336, 792), (1326, 783),
         (1325, 766), (1335, 751), (1350, 744), (1367, 740), (1370, 730), (1368, 721), (1356, 718), (1342, 723), (1336, 733)]
MAX_A_HOLE = [(1364, 748), (1350, 753), (1343, 765), (1345, 777), (1352, 778), (1360, 769)]
MAX_X = [(1419, 716), (1441, 716), (1452, 741), (1476, 716), (1487, 716), (1457, 752), (1474, 792), (1451, 792), (1441, 766), (1418, 792), (1405, 792), (1436, 754)]

# ---- 山吹色のときの「Max」（写真のせん断を直してから使う） ---------------------------------------
OLD_ORG, OLD_K = (180.0, 70.0), 3.75
OLD_M = [(193, 444), (262, 88), (317, 303), (390, 78), (454, 458), (398, 455), (376, 265), (340, 372), (317, 308), (296, 370), (264, 265), (242, 446)]
OLD_RED = [(317, 308), (340, 372), (316, 448), (296, 370)]
OLD_A = [(485, 241), (492, 192), (512, 182), (545, 177), (575, 179), (596, 189), (606, 204), (609, 235), (610, 330), (613, 464), (565, 461), (566, 317), (540, 328), (520, 342), (506, 360), (501, 385), (504, 410),
         (513, 421), (555, 425), (549, 462), (520, 460), (492, 456), (471, 440), (459, 415), (456, 380), (463, 350), (480, 325), (510, 303), (540, 285), (559, 268), (567, 247), (564, 231), (553, 222), (530, 222), (508, 228)]
OLD_X = [(617, 178), (675, 177), (714, 284), (758, 176), (818, 176), (748, 322), (813, 476), (757, 472), (713, 356), (664, 468), (613, 464), (615, 452), (681, 322)]


def spline(pts, n=8):
    """点を通る滑らかな曲線（Catmull-Rom）"""
    p = np.array(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        t = np.linspace(0, 1, n, endpoint=i == len(q) - 3)[:, None]
        a, b, c, d = q[i - 1:i + 3]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out)


class Canvas:
    def __init__(self, name, org, k):
        self.w, self.h = RECT[name][2:]
        self.org, self.k = org, k
        self.im = Image.new("RGBA", (self.w * SS, self.h * SS), (*PAPER, 0))

    def px(self, p):
        return (np.asarray(p, float) - self.org) * self.k * SS

    def mask(self, *polys, holes=()):
        m = Image.new("L", self.im.size, 0)
        d = ImageDraw.Draw(m)
        for p in polys:
            d.polygon([tuple(v) for v in self.px(p)], fill=255)
        for p in holes:
            d.polygon([tuple(v) for v in self.px(p)], fill=0)
        return m

    def paint(self, mask, col):
        """col: 色、または (H, W, 3) の配列"""
        src = Image.new("RGB", self.im.size, col) if isinstance(col, tuple) else Image.fromarray(np.uint8(col), "RGB")
        rgb, al = self.im.convert("RGB"), self.im.getchannel("A")
        # 透明なところは色を混ぜない（縁が濁らない）
        rgb = Image.composite(src, rgb, ImageChops.lighter(mask, ImageChops.multiply(mask.point(lambda v: 255 if v else 0), al.point(lambda v: 0 if v else 255))))
        self.im = Image.merge("RGBA", (*rgb.split(), ImageChops.lighter(al, mask)))

    def text(self, box, s, font, col, anchor_h=None):
        """文字列を写真の枠 (x0, y0, x1, y1) にぴったり合わせて描く"""
        f = ImageFont.truetype(font, 300)
        t = Image.new("L", (300 * max(2, len(s)), 460), 0)
        ImageDraw.Draw(t).text((40, 40), s, font=f, fill=255)
        t = t.crop(t.getbbox())
        (x0, y0), (x1, y1) = self.px(box[:2]), self.px(box[2:])
        t = t.resize((max(1, int(x1 - x0)), max(1, int(y1 - y0))), Image.LANCZOS)
        m = Image.new("L", self.im.size, 0)
        m.paste(t, (int(x0), int(y0)))
        self.paint(m, col)

    def ramp(self, a, b, c0, c1):
        """a から b へ色が変わる面"""
        (ax, ay), (bx, by) = self.px(a), self.px(b)
        y, x = np.mgrid[0:self.im.height, 0:self.im.width].astype(np.float32)
        L = (bx - ax) ** 2 + (by - ay) ** 2
        t = np.clip(((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L, 0, 1)
        t = t * t * (3 - 2 * t)
        return np.stack([c0[i] + (c1[i] - c0[i]) * t for i in range(3)], -1)

    def image(self):
        return self.im.resize((self.w, self.h), Image.BOX)


def grow(m, r):
    """r 画素だけ太らせる"""
    for _ in range(max(1, int(round(r / 4)))):
        m = m.filter(ImageFilter.MaxFilter(9))
    return m


def birds():
    c = Canvas("birds", BIRD_ORG, BIRD_K)
    j = lambda *a: np.vstack([np.asarray(q, float) for q in a])
    A = j(spline(A_TAIL), spline(A_WING), A_TIPS, spline(A_FRONT), spline(A_NECK), spline(A_BELLY))
    B = j(spline(B_TOP), spline(B_BACK), spline(B_NECK), spline(B_FRONT), B_TIPS, spline(B_REAR), spline(B_TAIL[:4]), B_TAIL[4:])
    C = j(spline(C_TAIL), spline(C_REAR), C_TIPS, spline(C_FRONT), spline(C_NECK), spline(C_BELLY))
    heads = [spline(q) for q in (A_RED, B_RED, C_RED)]
    beaks = [spline(q, 4) for q in (A_BEAK, B_BEAK, C_BEAK)]
    hulls = [spline(A_HULL + A_HULL[:0]), np.array(A_REAR_HULL), np.array(B_HULL), np.array(B_HULL2), np.array(C_HULL)]
    hulls[0] = j(hulls[0], [(368, 412), (300, 520)])
    every = c.mask(A, B, C, A_REAR, B_WING2, *heads, *beaks, *hulls)
    c.paint(grow(every, 2.2 * BIRD_K * SS), PAPER)
    c.paint(c.mask(A_REAR), MAUVE)
    c.paint(c.mask(B_WING2, B_SHADE), MAUVE)
    c.paint(c.mask(A), c.ramp((276, 590), (338, 575), PALE, PINK))
    c.paint(c.mask(B), c.ramp((636, 560), (716, 512), PALE, PINK))
    c.paint(c.mask(C), c.ramp((1010, 400), (1185, 455), PALE, PINK))
    c.paint(c.mask(spline(C_INNER)), PINK)
    c.paint(c.mask(j(spline(B_TOP), spline(B_BACK), spline(B_NECK), [(700, 420), (640, 372), (600, 377), (566, 374)], spline(B_TAIL[:4]), B_TAIL[4:])), PINK)
    c.paint(c.mask(j(spline(A_TAIL), [(330, 666), (420, 600), (450, 649)], spline(A_NECK), spline(A_BELLY))), PINK)
    c.paint(c.mask(j(spline(C_TAIL), [(1090, 530), (1200, 560)], spline(C_BELLY))), PINK)
    c.paint(c.mask(*heads), RED)
    c.paint(c.mask(*beaks), INK)
    return c.image()


def _jr(c, x, yb, h, col):
    """JR マーク（J と R の角ばった形）"""
    s, w = h * 0.26, h * 1.78
    j = [(x, yb), (x, yb - s), (x + .26 * w, yb - s), (x + .32 * w, yb - s * 1.35), (x + .32 * w, yb - h), (x + .32 * w + s, yb - h), (x + .32 * w + s, yb - s * .9), (x + .32 * w + s * .2, yb)]
    a = x + .60 * w
    r = [(a, yb), (a, yb - h), (x + .92 * w, yb - h), (x + w, yb - .86 * h), (x + w, yb - .50 * h), (x + .93 * w, yb - .36 * h), (x + .86 * w, yb - .36 * h), (x + w, yb), (x + w - s * 1.25, yb),
         (x + .73 * w, yb - .36 * h - s * .2), (x + .73 * w, yb - .36 * h - s * .7), (x + w - s * 1.05, yb - .60 * h), (x + w - s * 1.05, yb - .74 * h), (a + s, yb - .74 * h), (a + s, yb)]
    c.paint(c.mask(j, r), col)


def label(side):
    """「Multi Amenity Express / JR EAST JAPAN RAILWAY COMPANY / Max」。左側面では Max が左に来る"""
    c = Canvas("label_" + side, LAB_ORG, LAB_K)
    P, dm, dt, de = PLATE, 0.0, 0.0, 0.0
    if side == "l":
        P, dm, dt, de = PLATE_L, -567.0, 142.0, 310.0
    c.paint(grow(c.mask(P), 4), PAPER)
    c.text((797 + dt, 717, 1200 + dt, 755), "Multi Amenity Express", LATIN % "BoldItalic", NAVY)
    _jr(c, 619 + de, 787, 22, NAVY)
    c.text((675 + de, 768, 1192 + de, 788), "EAST JAPAN RAILWAY COMPANY", LATIN % "Bold", NAVY)
    sh = lambda p, dx, dy=0: np.asarray(p, float) + (dx + dm, dy)
    let = lambda dx, dy=0: c.mask(sh(MAX_M, dx, dy), sh(MAX_X, dx, dy), sh(spline(MAX_A), dx, dy), holes=[sh(MAX_A_HOLE, dx, dy)])
    c.paint(let(11, 1), PINK)
    c.paint(grow(let(0), 10), PAPER)
    c.paint(let(0), INK)
    return c.image()


def old_max():
    c = Canvas("max", OLD_ORG, OLD_K)
    # 斜めから撮った写真なので、文字の下端の傾きと、右ほど大きく写る分を戻す
    fix = lambda p: np.array([(x, 445 - (444 + .0516 * (x - 193) - y) / (1 + .00027 * (x - 262))) for x, y in p], float)
    a = fix(OLD_A)
    A = np.vstack([a[:1], spline(a[1:8], 6), a[8:10], a[10:11], spline(a[11:18], 6), a[18:20], spline(a[19:], 6)])
    M, R, X = fix(OLD_M), fix(OLD_RED), fix(OLD_X)
    base = 445.0
    # 影は右へずらした字形を、黄色い横縞で塗る
    sh = c.mask(*[q + (29, -2) for q in (M, A, X, R)])
    y = np.arange(c.im.height) / (OLD_K * SS) + OLD_ORG[1]
    st = Image.fromarray(np.uint8(np.where(((base - y) % 17.4 < 8.6)[:, None], 255, 0) * np.ones((1, c.im.width), np.uint8)), "L")
    c.paint(ImageChops.multiply(sh, st), (244, 186, 40))
    c.paint(c.mask(M, A, X), (24, 52, 158))
    c.paint(c.mask(R), (206, 22, 30))
    # 帯の中の 2 行
    c.text((309, 461, 663, 489), "Multi Amenity Express", LATIN % "Bold", (28, 38, 92))
    _jr(c, 324, 511, 13, (44, 140, 60))
    c.text((351, 498, 643, 511), "EAST JAPAN RAILWAY COMPANY", LATIN % "Bold", (28, 38, 92))
    return c.image()


def _small(name, bg=(255, 255, 255, 0)):
    w, h = RECT[name][2:]
    im = Image.new("RGBA", (w * SS, h * SS), bg)
    return im, ImageDraw.Draw(im), w * SS, h * SS


def _fit(d, box, s, font, col, k=1.0):
    x0, y0, x1, y1 = box
    sz = int((y1 - y0) * 1.3 * k)
    f = ImageFont.truetype(font, sz)
    while d.textlength(s, font=f) > (x1 - x0) and sz > 6:
        sz -= 2
        f = ImageFont.truetype(font, sz)
    d.text(((x0 + x1) / 2, (y0 + y1) / 2), s, font=f, fill=col, anchor="mm")


def mark_atlas(var):
    v = S.VARIANTS[var]
    A = Image.new("RGBA", ATLAS, (*PAPER, 0))

    def put(name, im):
        x, y, w, h = RECT[name]
        A.paste(im if im.size == (w, h) else im.resize((w, h), Image.BOX), (x, y))
    if v["logo"] == "toki":
        put("birds", birds())
        put("label_r", label("r"))
        put("label_l", label("l"))
    else:
        put("max", old_max())
    silver = (196, 200, 206)
    for no in range(1, 17):
        im, d, w, h = _small(f"number{no}", (*silver, 0))
        _fit(d, (0, 0, w, h), S.number(no, var), LATIN % "Bold", (*silver, 255), .95)
        put(f"number{no}", im)
    im, d, w, h = _small("nosmoke", (*PAPER, 0))
    red = (208, 60, 58, 255)
    d.ellipse((6, 6, w - 6, h - 6), fill=red)
    d.ellipse((40, 40, w - 40, h - 40), fill=(248, 248, 244, 255))
    d.rectangle((90, 190, 250, 226), fill=(60, 60, 62, 255))
    d.rectangle((262, 190, 296, 226), fill=red)
    d.line((82, 82, w - 82, h - 82), fill=red, width=34)
    put("nosmoke", im)
    for name, unit in (("unit", v["unit"]), ("unit2", S.SECOND["unit"])):
        im, d, w, h = _small(name, (236, 238, 240, 0))
        _fit(d, (0, 0, w, h), unit, LATIN % "Bold", (236, 238, 240, 255), .8)
        put(name, im)
    im, d, w, h = _small("green", (*PAPER, 0))
    clover(d, w / 2, h / 2, w * .47, (*PAPER, 255), .0)
    clover(d, w / 2, h / 2, w * .43, (28, 160, 92, 255), 14)
    put("green", im)
    # 「2 階グリーン車 / 1 階普通車」の案内
    im, d, w, h = _small("floors", (70, 72, 76, 0))
    d.rounded_rectangle((4, 4, w - 4, h - 4), 46, fill=(66, 68, 72, 255))
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((18, 18, w - 18, h - 18), 36, fill=255)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    l = ImageDraw.Draw(lay)
    for y0, y1 in ((0, h / 2 - 8), (h / 2 + 8, h)):
        l.polygon([(0, y0), (w * .30, y0), (w * .20, y1), (0, y1)], fill=(244, 244, 244, 255))
    l.rectangle((0, h / 2 - 9, w, h / 2 + 9), fill=(244, 244, 244, 255))
    im.paste(lay, (0, 0), ImageChops.multiply(lay.getchannel("A"), m))
    ink, pap = (40, 42, 46, 255), (244, 244, 244, 255)
    for i, (n, e, a, b) in enumerate((("2階", "2nd Floor", "グリーン車", "Green Car"), ("1階", "1st Floor", "普通車", "Ordinary Car"))):
        y = i * h / 2
        _fit(d, (30, y + 60, w * .22, y + 190), n, KANJI, ink)
        _fit(d, (30, y + 210, w * .205, y + 260), e, LATIN % "Regular", ink)
        _fit(d, (w * .30, y + 60, w * (.72 if i == 0 else .94), y + 200), a, KANJI, pap)
        _fit(d, (w * .34, y + 220, w * (.68 if i == 0 else .9), y + 290), b, LATIN % "Regular", pap)
    clover(d, w * .85, h * .25, h * .15, (30, 150, 84, 255), 10)
    put("floors", im)
    c = Canvas("jr", (0, 0), 1.0)
    c.im = Image.new("RGBA", c.im.size, (*silver, 0))
    _jr(c, 22, 138, 126, silver)
    put("jr", c.image())
    for n, t in (("plate_a", "川崎重工"), ("plate_b", "JR東日本")):
        im, d, w, h = _small(n, (150, 150, 146, 0))
        d.ellipse((4, 4, w - 4, h - 4), fill=(150, 150, 146, 255))
        d.ellipse((22, 20, w - 22, h - 20), outline=(214, 214, 208, 255), width=12)
        _fit(d, (110, 120, w - 110, h - 130), t, KANJI, (222, 222, 216, 255))
        put(n, im)
    im, d, w, h = _small("jack", (*silver, 0))
    d.polygon([(w / 2, 20), (w - 30, h - 20), (30, h - 20)], outline=(*silver, 255), width=20)
    put("jack", im)
    return A


def clover(d, x, y, r, col, gap):
    """四つ葉（グリーン車のマーク）"""
    q = r * .52
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = x + sx * q * .92, y + sy * q * .92
            d.ellipse((cx - q, cy - q, cx + q, cy + q), fill=col)
    d.rectangle((x - q * 1.02, y - q * 1.7, x + q * 1.02, y + q * 1.7), fill=col)
    d.rectangle((x - q * 1.7, y - q * 1.02, x + q * 1.7, y + q * 1.02), fill=col)
    if gap:
        for s in (-1, 1):
            d.line((x - r * .82, y - s * r * .82, x + r * .82, y + s * r * .82), fill=(*PAPER, 255), width=int(gap))


# ---- 表示器 --------------------------------------------------------------------
LED_K = 8                                                   # 1 ドットの画素数
_cell = lambda n: (int(n[0] * LED_K * 1.05), int(n[1] * LED_K * 1.10))
LED_N = {"led": (124, 40), "led_small": (64, 24), "led_car": (28, 24)}          # 表示の大きさ（ドット）
LED_SIZE = (2 * _cell((124, 40))[0], _cell((124, 40))[1] + 3 * _cell((64, 24))[1])


def _led_box(kind, no):
    """表示の画像の中の区画 (x, y, 幅, 高さ)"""
    w, h = _cell(LED_N[kind])
    big, small = _cell(LED_N["led"])[1], _cell(LED_N["led_small"])[1]
    if kind == "led_car":
        return (no - 1) % 8 * w, big + small + (no - 1) // 8 * h, w, h
    return (w if no in S.FREE else 0), (0 if kind == "led" else big), w, h


def led_rect(kind, no):
    """号車 no の表示の (u0, v0, u1, v1)（v は上向き）"""
    x, y, w, h = _led_box(kind, no)
    return x / LED_SIZE[0], 1 - (y + h) / LED_SIZE[1], (x + w) / LED_SIZE[0], 1 - y / LED_SIZE[1]


def led_shift(s, no, to):
    """号車 no の表示を貼った soup の UV を、号車 to の表示へ移す"""
    for t in s.T:
        c = t.mean(1)
        for kind in LED_N:
            a, b = np.array(led_rect(kind, no)), np.array(led_rect(kind, to))
            t[((c > a[:2]) & (c < a[2:])).all(1)] += b[:2] - a[:2]
    return s


def _led_cell(kind, no):
    """ドット表示。1 ドットずつ描く"""
    OR, GR, RD = (255, 168, 40), (96, 255, 60), (255, 44, 36)
    n, free = LED_N[kind], no in S.FREE
    im = Image.new("RGB", n, (4, 4, 5))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    ja, en, col = ("自由席", "NON-RSV.", OR) if free else ("指定席", "RESERVED", GR)
    if kind == "led":
        d.rounded_rectangle((3, 3, 53, 36), 4, outline=OR)
        d.text((28, 12), "Max", font=ImageFont.truetype(LATIN % "Bold", 17), fill=OR, anchor="mm")
        d.text((28, 27), "と き", font=ImageFont.truetype(KANJI, 15), fill=OR, anchor="mm")
        d.text((90, 13), ja, font=ImageFont.truetype(KANJI, 20), fill=col, anchor="mm")
        d.text((90, 31), en, font=ImageFont.truetype(LATIN % "Bold", 11), fill=OR, anchor="mm")
    elif kind == "led_small":
        d.text((32, 12), ja, font=ImageFont.truetype(KANJI, 18), fill=col, anchor="mm")
    else:
        d.text((14, 12), str(no), font=ImageFont.truetype(LATIN % "Bold", 25), fill=OR, anchor="mm")
    k = LED_K
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    dot = np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0)
    a = a * np.tile(dot, (n[1], n[0]))[..., None]
    w, h = _cell(n)
    out = Image.new("RGB", (w, h), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((w - n[0] * k) // 2, (h - n[1] * k) // 2))
    return out


def led():
    """全車の表示を 1 枚に並べた画像"""
    im = Image.new("RGB", LED_SIZE, (5, 5, 6))
    for kind, cars in (("led", (1, 5)), ("led_small", (1, 5)), ("led_car", range(1, 17))):
        for no in cars:
            im.paste(_led_cell(kind, no), _led_box(kind, no)[:2])
    return im


# ---- 座席 ----------------------------------------------------------------------
# 座席は 1 材質にまとめる: 3 種類のモケット（0.9 m 四方）と、無地の色見本を 1 枚の画像に並べる
SEAT_PX, SEAT_M = 2048, .90
_Q = 1000
SEAT_CLOTH = {"seat_green": (12, 12), "seat_ord": (1036, 12), "seat_up": (12, 1036)}
SEAT_PLAIN = {"seat_side": (40, 46, 54), "arm_grey": (122, 126, 124), "table": (138, 141, 135), "arm_black": (34, 34, 37), "cover_white": (236, 235, 230),
              "cover_yellow": (214, 158, 28), "leg": (92, 96, 95), "net": (54, 58, 62), "brass": (176, 146, 84), "wire": (196, 198, 200)}


def seat_uv(mat, q):
    """モケットは寸法 q [m] をそのまま、無地は色見本の中の 1 点にする"""
    q = np.asarray(q, float)
    if mat in SEAT_CLOTH:
        x, y = SEAT_CLOTH[mat]
        p = np.array([x, y]) + (.5 + np.clip(q / SEAT_M, -.5, .5) * [1, -1]) * _Q
    else:
        i = list(SEAT_PLAIN).index(mat)
        p = np.broadcast_to([1036 + 250 * (i % 4) + 120, 1036 + 250 * (i // 4) + 120], q.shape)
    return np.stack([p[..., 0] / SEAT_PX, 1 - p[..., 1] / SEAT_PX], -1)


# 2 階の普通席の柄の 1 周期 [写真]。上向きの三角形と、その右の下向きの三角形の色（上の段から）
CLOTH_KEY = "stTmvpgdy"      # 紺鼠、明るい紺鼠、青緑、赤紫、菫、灰桃、金、深緑、若草
CLOTH_COL = [(70, 78, 146), (90, 98, 166), (46, 136, 170), (136, 62, 156), (106, 70, 168), (140, 110, 152), (184, 146, 92), (40, 66, 84), (126, 150, 156)]
CLOTH_UP = ["dvsmtp", "tTTTsp", "mtpdvm", "spTTps"]
CLOTH_DOWN = ["ypgsmp", "ststpT", "smtypg", "TsstTt"]


def moquette(kind, n=1536):
    """モケットの柄。0.9 m 四方 = n 画素"""
    yy, xx = np.mgrid[0:n, 0:n]
    a = np.zeros((n, n, 3))
    if kind == "seat_up":
        # 2 階の普通席: 横長の三角形が上向き・下向きに交互に並ぶ。柄は横 6 組・縦 4 段の繰り返しで、座面の近接写真から 1 周期を読み取った。
        # 底辺 37.5 mm、1 段 14 mm（写真では座席の幅 450 mm に約 11.5 組）
        j, t = yy * 64 // n, (yy * 64 / n) % 1
        x = xx * 24 / n                                     # 三角形の底辺を 1 とした横の位置
        half = np.array([0, .5, 0, 0])[j % 4]               # 2 段目だけ半分ずれる
        i, f = np.floor(x - half + .5).astype(int), (x - half + .5) % 1
        up = np.abs(f - .5) < .5 * t                        # 上向きの三角形の中
        i2 = np.floor(x - half).astype(int)
        U, D = (np.array([[CLOTH_KEY.index(c) for c in r] for r in q]) for q in (CLOTH_UP, CLOTH_DOWN))
        k = np.where(up, U[j % 4, i % 6], D[j % 4, i2 % 6])
        a = np.array(CLOTH_COL, float)[k]
        a = a * np.where((k > 0) & (yy * 384 // n % 2 == 0), .86, 1.04)[..., None]       # 色糸の細い横縞
    else:
        cell = 32
        rng = np.random.default_rng(444 if kind == "seat_green" else 25)
        if kind == "seat_green":
            ground = [(28, 44, 58), (24, 60, 66), (20, 30, 44), (40, 74, 76)]
            line = [(172, 160, 62), (150, 146, 70), (62, 104, 100)]
        else:
            ground = [(158, 112, 78), (190, 152, 106), (104, 132, 132), (92, 62, 56), (178, 138, 96), (122, 138, 134)]
            line = [(216, 178, 122), (112, 146, 146), (84, 56, 52), (204, 166, 116)]
        m = n // cell
        used = np.zeros((m, m), bool)
        for j in range(m):
            for i in range(m):
                if used[j, i]:
                    continue
                w, h = rng.integers(1, 4), rng.integers(1, 3)
                js, is_ = (j + np.arange(h)) % m, (i + np.arange(w)) % m
                js, is_ = js[~used[js, i]], is_[~used[j, is_]]
                used[np.ix_(js, is_)] = True
                g, l = np.array(ground[rng.integers(len(ground))], float), np.array(line[rng.integers(len(line))], float)
                k = rng.integers(0, 5 if kind == "seat_green" else 7)
                for jj in js:
                    for ii in is_:
                        s = np.s_[jj * cell:(jj + 1) * cell, ii * cell:(ii + 1) * cell]
                        x, y = xx[s], yy[s]
                        p = [y % 8 < 3, (y % 8 < 3) & (x % 16 < 13), (x + y) % 16 < 4, y % 16 < 0, y % 5 < 2, (x % 16 < 5) & (y % 16 < 5), np.abs(x % 16 - 8) + np.abs(y % 16 - 8) < 5][k]
                        a[s] = np.where(p[..., None], l, g)
    a = a * (0.93 + 0.07 * np.sign(np.sin(np.pi * xx / 2 + .4) * np.sin(np.pi * yy / 2 + .4)))[..., None]
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def seat_atlas():
    im = Image.new("RGB", (SEAT_PX, SEAT_PX), (60, 62, 66))
    for k, (x, y) in SEAT_CLOTH.items():
        m = moquette(k).resize((_Q, _Q), Image.LANCZOS)
        im.paste(m.resize((_Q + 24, _Q + 24)), (x - 12, y - 12))        # 縁の色を外へのばす
        im.paste(m, (x, y))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(SEAT_PLAIN.values()):
        x, y = 1036 + 250 * (i % 4), 1036 + 250 * (i // 4)
        d.rectangle((x, y, x + 240, y + 240), fill=c)
    return im


def _noise(h, w, cells, rng):
    g = rng.random((cells[0] + 2, cells[1] + 2))
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(sh):
    """塗装に掛ける灰色の画像（1 両分）。裾と台車まわり、妻面の近く、屋根が少し汚れ、扉と窓の縁に影がつく。
    横 = d / TEX_L、縦 = 屋根の中心からの弧長 / TEX_S (surf.Shell.tex と同じ)"""
    from surf import ROWS, TEX_L, TEX_M, TEX_S
    W, H = 4096, 4096 // ROWS
    rng = np.random.default_rng(440 + S.NO)
    d = (np.arange(W) + .5) / W * TEX_L
    s = np.abs(((np.arange(H) + .5) / H - TEX_M) / (1 - 2 * TEX_M)) * TEX_S          # 余白では中心線で折り返す
    i = np.clip(np.searchsorted(sh.d, d), 0, len(sh.d) - 1)
    z = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 2]) for k in i], 1)
    y = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 1]) for k in i], 1)
    D = np.broadcast_to(d, (H, W))
    n1, n2, st = _noise(H, W, (10, 60), rng), _noise(H, W, (16, 110), rng), _noise(H, W, (3, 900), rng)
    nose = np.clip((3.2 - D) / 1.0, 0, 1) if S.HEAD else 0 * D
    a = 0.15 * np.clip((.78 - z) / .6, 0, 1) * (.55 + .6 * n1)
    for c in S.BOGIE_D:
        r = np.hypot((D - c) / 2.3, (z - .25) / .62)
        a += .19 * np.clip(1.15 - r, 0, 1) * (.5 + .7 * n2)
    a += .05 * np.clip((1.3 - z), 0, 1) * (.4 + st)
    a += .045 * np.clip(st - .55, 0, 1) * np.clip((4.0 - z) / 2.0, 0, 1)
    a += .10 * np.clip((z - 4.18) / .22, 0, 1) * (.35 + .9 * n1) * (np.clip((D - 9.6) / 3, 0, 1) if S.HEAD else 1)
    for e, sg in ((S.D_END - .8, 1),) if S.HEAD else ((S.D_END - .8, 1), (S.D0 + .8, -1)):
        a += .13 * np.clip((D - e) * sg / .8, 0, 1) * (.5 + .7 * n2)
    for d0, d1, _s in S.PITS:                                # パンタグラフのまわりのすり粉
        a += .16 * np.clip(1.3 - np.abs(D - .5 * (d0 + d1)) / 1.8, 0, 1) * np.clip((z - 4.0) / .4, 0, 1) * (.4 + .8 * n1)
    a *= .75 * (1 - .65 * nose)
    # 屋根は洗浄機が届かないので、全体が灰色に汚れている [写真]。前後に流れた濃淡をつける
    k, y0, y1 = S.ROOF_SOIL
    w = np.clip((y1 - y) / (y1 - y0), 0, 1) * (z > 3.6)
    w = w * w * (3 - 2 * w)
    if S.HEAD:
        w = w * np.clip((D - S.NOSE_BAR[0]) / .012 + .5, 0, 1)
    flow = _noise(H, W, (46, 7), rng)
    soil = k * w * (.90 + .12 * flow + .08 * n1)

    def edge(x0, x1, z0, z1, r, w, k):
        """角の丸い四角の縁につく影"""
        c = slice(*np.searchsorted(d, (x0 - 4 * w, x1 + 4 * w)))       # 影のつく範囲だけ計算する
        ax, az = np.maximum(x0 + r - D[:, c], D[:, c] - x1 + r), np.maximum(z0 + r - z[:, c], z[:, c] - z1 + r)
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0) - r
        a[:, c] = np.maximum(a[:, c], k * np.exp(-(o / w) ** 2) * (y[:, c] > 1.0))
    for q, _w in S.DOORS:
        edge(q[0] - .05, q[1] + .05, q[2] - .05, q[3] + .05, q[4] + .05, .035, .13)
    for x0, x1, z0, z1, r0, _m, sides in S.WINDOWS:
        if sides == "*":
            edge(x0, x1, z0, z1, r0, .024, .10)
    g = np.clip(1 - a, .55, 1.0)
    return Image.fromarray(np.uint8(np.stack([g ** .92, g, g ** 1.12], -1) * (1 - soil)[..., None] * 255))


def grime_atlas(shells):
    """8 両分を縦に並べる（上から 1 号車）"""
    im = Image.new("RGB", (4096, 4096), (255, 255, 255))
    for no in S.CARS:
        S.use(no)
        im.paste(grime(shells[no]), (0, 512 * (no - 1)))
    return im


def build(var, shells, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。汚れ・表示器・座席は塗装によらず同じ。
    reuse=True なら、書いてある画像をそのまま使う（export.py が並行に組み立てるとき）"""
    os.makedirs(outdir, exist_ok=True)
    out = {}
    for k, name, f in (("mark", f"e4_{var}_mark.png", lambda: mark_atlas(var)), ("led", "e4_led.png", led),
                       ("seat", "e4_seat.jpg", seat_atlas), ("grime", "e4_grime.jpg", lambda: grime_atlas(shells))):
        path = os.path.join(outdir, name)
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=90)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = name
        out[k] = b
    return out


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1]
