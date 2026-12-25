"""印刷キット: 窓、扉、前面窓、前照灯、排障器、屋根の格子、幌、連結器、ワイパー。

窓と扉は車体の内側からはめる。表の面は車体の曲面そのもの、裏のつばは平らなので、
裏を下にしてそのまま印刷でき、接着面が広く、外から押しても抜けない向きになる。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator as Pc

import body
import kit_body as KB
import kit_geom as G
import kit_spec as Q
import spec as S
from kit_geom import add, box, common, cut, cyl, mirrored, prism
from mesh import inside, resample, rrect, unit

MM = Q.MM
SINK = {"window": .10, "door": .30, "door_glass": .45}         # 車体の面から引っ込める量


def _span(F, d0, d1):
    return dict(d0=max(d0 - 4, 9.0), d1=d1 + 4, step=1.2)


def inset(F, loops, plate, sink, d0, d1, holes=(), t=Q.WALL):
    """内側からはめる板: 開口に入る部分 (loops) と、裏のつば (plate)。(立体, 平らな裏の y)"""
    sp = _span(F, d0, d1)
    st = tuple(np.linspace(d0 - 3, d1 + 3, 5))
    back = F.inner(t + .06, sp["d0"], sp["d1"], sp["step"], st)
    P, _ = G.tri_arrays(back)
    lo, hi = np.min(plate, 0), np.max(plate, 0)
    # つばの範囲で壁の内面がいちばん内側に来る y から、つばの厚みだけ内へ
    R = F.rings(np.linspace(d0, d1, 6), t + .06)[:, :len(F.q)]
    ys = []
    for r in R:
        i = int(np.argmax(r[:, 1]))
        for z in np.linspace(lo[1], hi[1], 24):
            seg = r[:i + 1] if z >= r[i, 2] else r[i:]
            o = np.argsort(seg[:, 2])
            ys.append(np.interp(z, seg[o, 2], seg[o, 1]))
    yb = min(ys) - Q.FLANGE_T
    o = common(prism(plate, "XZ", yb, 30), back)
    front = F.inner(sink, sp["d0"], sp["d1"], sp["step"], st)
    add(o, common(KB.merge([prism(G.grow(q, -Q.FIT), "XZ", yb, 30) for q in loops]), front))
    for h in holes:
        cut(o, h)
    return o, yb


def windows(F):
    """客室の窓。2 階・1 階それぞれ、片側の窓を裏の帯でつないだ 1 部品（左側）"""
    out = {}
    for name, row in zip(("windows_upper", "windows_lower"), KB.window_boxes()):
        d0, d1, z0, z1 = KB.strip_box(row)
        o, _ = inset(F, [KB.loop_xz(b) for b in row], rrect(-d1, -d0, z0, z1, 1.6, 6), SINK["window"], d0, d1)
        out[name] = o
    b = KB.SMALL_WINDOW
    d0, d1, z0, z1 = KB.strip_box([b])
    out["window_rear"] = inset(F, [KB.loop_xz(b)], rrect(-d1, -d0, z0, z1, 1.6, 6), SINK["window"], d0, d1)[0]
    return out


def doors(F):
    """扉（左側）と、扉の窓"""
    out = {}
    for name, (bx, win) in KB.DOORS.items():
        g = Q.FLANGE
        # 乗務員扉の上端は屋根の丸みにかかるので、つばを上まで延ばさない
        d0, d1, z0, z1 = MM(bx[0]) - g, MM(bx[1]) + g, MM(bx[2]) - 1.0, MM(bx[3]) + (-1.6 if name == "crew" else g)
        w = KB.loop_xz(win)
        o, yb = inset(F, [KB.loop_xz(bx)], rrect(-d1, -d0, z0, z1, 1.4, 6), SINK["door"], d0, d1)
        seat = 1.0                                               # 扉の裏の、窓のつばが入る段
        cut(o, prism(w, "XZ", 10, 30), prism(G.grow(w, .8), "XZ", 10, yb + seat))
        if name == "crew":                                       # 取っ手のくぼみ
            P, _ = F.side([(8.408, 2.140)])
            cut(o, prism(rrect(P[0, 0] - .35, P[0, 0] + .35, P[0, 2] - .95, P[0, 2] + .95, .3, 5), "XZ", P[0, 1] - .75, 30))
        out["door_" + name] = o
        glass = prism(G.grow(w, .8 - Q.FIT), "XZ", yb, yb + seat - .08)
        sp = _span(F, d0, d1)
        plug = common(prism(G.grow(w, -Q.FIT), "XZ", yb + .2, 30), F.inner(SINK["door_glass"], sp["d0"], sp["d1"], sp["step"]))
        out["glass_door_" + name] = add(glass, plug)
    return out


def windscreen(F, L):
    """前面窓。裏は平らにつぶした中実の塊なので、支えなしで印刷できる"""
    fr, uv = KB.screen_frame(F, L)
    o = common(prism(G.grow(uv, Q.FLANGE), fr, -14, 9), F.inner(Q.WALL + .06, 30, 75, .8))
    # つばのいちばん低いところから、つばの厚みだけ下で平らに切る
    hs = np.arange(-14, 9, .1)
    e = G.grow(uv, Q.FLANGE)
    q = np.vstack([fr[0] + e[:, :1] * fr[1] + e[:, 1:] * fr[2] + k * fr[3] for k in hs])
    q[:, 1] = np.abs(q[:, 1])
    dep = F.depth(q).reshape(len(hs), -1)
    h = hs[np.argmax(dep < Q.WALL + .06, 0)]             # 縁の各点で、壁の内面に出る高さ
    low = h.min() - Q.FLANGE_T
    common(o, prism(G.grow(uv, Q.FLANGE + 1), fr, low, 9))
    add(o, common(prism(G.grow(uv, -Q.FIT), fr, low + .5, 9), F.inner(SINK["window"], 30, 75, .6)))
    # 前と横のガラスの間の柱、中央の継ぎ目（浅い溝。黒く塗る目印）
    c = []
    for y0, y1 in (S.SCREEN_BAR, ):
        for y in (y0, y1):
            d = np.linspace(3.80, 5.10, 14)
            pt = L.sh.top(np.stack([d, y - .028 * (d - 4.072) / .81], 1))
            c.append(G.sweep(F.pos(pt), F.nor(pt), Q.LINE_W, .4, Q.LINE_D))
    c = KB.merge(c)
    d = np.linspace(3.84, 4.72, 12)
    mid = np.stack([d, d * 0], 1)
    cut(o, mirrored(c), c, G.sweep(F.pos(mid) * [1, 0, 1], F.nor(mid) * [1, 0, 1], Q.LINE_W, .4, Q.LINE_D))
    return o


def headlight(F, L):
    """前照灯のレンズ（左）。裏の 2 つのくぼみに銀を塗ると灯に見える"""
    fr, uv, floor = KB.lamp_frame(F, L)
    o = common(prism(G.grow(uv, -Q.FIT), fr, floor + .08, 8), F.inner(.05, 18, 48, .6))
    O, U, V, A = fr
    e = resample(G.grow(uv, -Q.FIT), .1, True)
    g = np.stack(np.meshgrid(np.arange(-4, 4, .05), np.arange(-4, 4, .05)), -1).reshape(-1, 2)
    room = np.where(inside(e, g), np.linalg.norm(g[:, None] - e, axis=2).min(1), 0)       # レンズの縁までの距離
    for p, r in S.LAMPS:                              # 灯の中心を、レンズに垂直な向きに重ねる。縁との間は 0.8 mm 以上残す
        q = F.to_mm(np.array([S.X_TIP - p[0], p[1], p[2]])) - O
        r = MM(r) * .92
        k = g[room > r + .8]
        x, y = k[np.argmin(np.linalg.norm(k - [q @ U, q @ V], axis=1))]
        c = O + U * x + V * y
        th = np.linspace(0, 2 * np.pi, 12, endpoint=False)
        ring = np.vstack([c, c + r * (np.cos(th)[:, None] * U + np.sin(th)[:, None] * V)])
        hs = np.arange(floor, 6, .05)
        dep = np.stack([F.depth(ring + A * k) for k in hs])
        top = min(floor + .75, hs[np.argmax(dep < .05, 0)].min() - .85)       # レンズを 0.8 mm 以上残す
        cut(o, cyl(c, A, r, floor - .5, top, r * .55, 28))
    return o


# ---- 排障器 --------------------------------------------------------------------
def plow(F):
    """排障器。details.plow と同じ下端・折れ線・くぼみの面を、中の詰まった立体にする"""
    g = np.unique(np.r_[np.linspace(0, 1, 60) ** 1.3, np.linspace(.93, 1, 10)])

    def along(a):
        a = np.array(a)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1))]
        return np.stack([Pc(s / s[-1], a[:, k])(g) for k in range(3)], 1)
    b, w = along(S.PLOW_BOTTOM), along(S.PLOW_VALLEY)
    b[:, 2] = b[:, 2].min()                                      # 下端を平らにそろえて、そのまま印刷台に置けるようにする
    R = np.array(S.PLOW_RIDGE)
    zr, back = Pc(R[:, 0], R[:, 1])(b[:, 0]), Pc(R[:, 0], R[:, 2])(b[:, 0])
    q = F.sh.near(w)
    q[0, 1] = 1.0
    H = F.sh.pos(q)
    X = lambda d: S.X_TIP - d
    lo = np.stack([X(b[:, 0]), b[:, 1], b[:, 2]], 1)
    rg = np.stack([X(b[:, 0] + back), b[:, 1], zr], 1)
    h = np.maximum(H[:, 2] - zr, .03)
    c1 = rg + np.stack([-back * .10, 0 * g, h * .50], 1)
    nh, v = F.sh.nor(q), rg - H
    v = v - nh * np.sum(v * nh, 1)[:, None]
    f = np.clip((2.068 - w[:, 0]) / .5, 0, 1)[:, None]
    c2 = H + .5 * (v * f + (rg - H) * (1 - f))
    k = np.linspace(0, 1, 9)[1:, None, None]
    curve = (1 - k) ** 3 * rg + 3 * k * (1 - k) ** 2 * c1 + 3 * k * k * (1 - k) * c2 + k ** 3 * H
    up = curve[-1] - nh * (1.6 / Q.K)                             # 車体の中まで延ばし、あとで車体の形に切る
    prof = np.concatenate([[lo, lo + (rg - lo) * .5, rg], curve, [up]]).transpose(1, 0, 2)      # (前後, 下から上, 3)
    prof = F.to_mm(prof)
    # 車体に沿うところも 0.85 mm の厚みを残す（元の面のままだと、縁が刃のように薄くなり、途中で車体にもぐる）
    p = prof[:, :-1].reshape(-1, 3)
    for _ in range(3):
        dep, nrm = F.near(p)
        p = p + nrm * np.maximum(dep + .85, 0)[:, None]
    prof[:, :-1] = p.reshape(prof[:, :-1].shape)
    prof[..., 1] = np.maximum(prof[..., 1], 0.0)
    prof[0, :, 1] = 0.0
    m, n = prof.shape[:2]
    # 左右の面を先端の縦線で縫い合わせ、上下と後ろにふたをする
    V = np.vstack([prof.reshape(-1, 3), (prof * [1, -1, 1]).reshape(-1, 3)])
    a = lambda i, j: i * n + j
    e = lambda i, j: a(i, j) if i == 0 else m * n + a(i, j)
    T = []
    for i in range(m - 1):
        for j in range(n - 1):
            T += [(a(i, j), a(i + 1, j), a(i + 1, j + 1)), (a(i, j), a(i + 1, j + 1), a(i, j + 1))]
            T += [(e(i, j), e(i + 1, j + 1), e(i + 1, j)), (e(i, j), e(i, j + 1), e(i + 1, j + 1))]
        for j in (0, n - 1):                                     # 下と上
            if i == 0:
                T.append((a(0, j), a(1, j), e(1, j)))
            else:
                T += [(a(i, j), a(i + 1, j), e(i + 1, j)), (a(i, j), e(i + 1, j), e(i, j))]
    for j in range(n - 1):                                       # 後ろ
        T += [(a(m - 1, j), a(m - 1, j + 1), e(m - 1, j + 1)), (a(m - 1, j), e(m - 1, j + 1), e(m - 1, j))]
    used = sorted({i for t in T for i in t})
    ix = {v: i for i, v in enumerate(used)}
    o = G.mesh(V[used], [tuple(ix[i] for i in t) for t in T])
    G.fix(o)
    return o


def plow_part(F):
    o = plow(F)
    hull = F.loft(F.rings(np.r_[np.linspace(.4, 4, 12), np.arange(4.5, 40, .6)], -.05))
    cut(o, hull)
    # 中央の後ろ寄りは車体の底との間が薄く（1 mm 未満に）なるので抜く
    cut(o, prism([(-20.8, 9.8), (-20.8, -9.8), (-25.5, -13.4), (-25.5, 13.4)], "XY", -5, 20))
    cut(o, *KB.screw_hole(KB.PLOW_SCREW, 0, MM(.196)))
    for y in (-KB.PLOW_PEG[1], KB.PLOW_PEG[1]):
        add(o, cyl((-KB.PLOW_PEG[0], y, 0), [0, 0, 1], 1.0, 3.0, 6.2, seg=20))
    return o


# ---- 屋根・後ろ・小物 ----------------------------------------------------------------
def roof_ac(F):
    """冷房の格子。屋根のくぼみに上からはめる"""
    d0, d1, hy = KB.AC
    g = Q.FIT
    o = common(box(-(d1 - g), -(d0 + g), -(hy - g), hy - g, KB.AC_Z + .05, 60), F.inner(.02, d0 - 6, d1 + 6, 2.0))
    a, b = d0 + g + .5, d1 - g - .5
    n = 10
    xs = np.linspace(a, b, n + 1)
    ys = [MM(v) for v in (0.0, .27, .52, .75, .955)]
    c = []
    for x0, x1 in zip(xs[:-1], xs[1:]):                           # 中央は角穴
        for y0, y1 in zip(ys[:-1], ys[1:]):
            for s in (-1, 1):
                c.append(box(-(x1 - .25), -(x0 + .25), s * (y0 + .25), s * (y1 - .25), 45, 60))
    for x in np.arange(a + .2, b - .3, .95):                      # 外側は細かい網
        for s in (-1, 1):
            c.append(box(-(x + .45), -x, s * (ys[-1] + .45), s * (hy - g - .7), 45, 60))
    c = cut(KB.merge(c), F.inner(.55, d0 - 6, d1 + 6, 2.0))
    return cut(o, c)


def gangway(F):
    """幌。妻板の浅い溝にはめる"""
    hw, g0, g1, ob, L = MM(.375), MM(1.285), MM(3.235), MM(.20), MM(.188)
    x = -Q.END
    r = lambda w: rrect(-hw - w, hw + w, g0 - w, g1 + w, max(.3 + w * .7, .3), 8)
    o = prism(r(ob), "YZ", x - L, x + .45)
    cut(o, prism(r(0), "YZ", x - 9, x + 3))
    t = x - .5 * L + .25                                         # じゃばらの溝
    ring = prism(r(ob + 2), "YZ", t - .5, t)
    cut(ring, prism(r(ob - .4), "YZ", t - 2, t + 2))
    cut(o, ring)
    return cut(o, KB.coupler_room(x - 9, x + 3))


def coupler(F):
    """密着連結器。床下の後ろの角穴に差し込む"""
    xf = -MM(S.LENGTH)
    z = MM(1.0)
    o = box(xf, xf + KB.HEAD, -MM(.18), MM(.18), z - MM(.17), z + MM(.17))
    add(o, box(xf + 3, -(Q.END - 12), -MM(.18), MM(.18), 10.05, 12.6))
    cy = .88
    add(o, cyl((xf, cy, z), [-1, 0, 0], .75, -1, 1.1, .4, 24))
    cut(o, cyl((xf, -cy, z), [1, 0, 0], .68, -1, 1.0, .4, 24))
    return o


def wiper(F, L):
    """ワイパー。車体の穴に軸を差す。寝かせて印刷できるように、厚み WIPER_T の平らな板の形にする。(立体, 印刷で上になる向き)"""
    on = lambda d, y, h: (lambda q: F.pos(q)[0] + F.nor(q)[0] * h)(L.sh.top([(d, y)]))
    p0 = WIPER_AT
    c0, n0 = on(*p0, 0), F.nor(L.sh.top([p0]))[0]
    way = [(*p0, .70), (3.738, .395, .75), (3.890, .425, .75), (4.062, .462, .70), (4.244, .500, .62), (4.386, .532, .60)]
    arm = body.spline([on(*w) for w in way], .8)
    g = np.linspace(0, 1, 14)
    d, y = 4.026 + .789 * g, .440 + .125 * g - .055 * g ** 3
    blade = np.array([on(a, b, .55) for a, b in zip(d, y)])
    # 軸の向きと腕の向きを含む面で寝かせる
    a = unit(np.cross(n0, blade.mean(0) + arm.mean(0) - 2 * c0))

    def rod(p, w):
        t = np.gradient(p, axis=0)
        return G.sweep(p, np.cross(t, a), 4.0, w / 2, w / 2)
    o = cyl(c0, n0, 1.0, .05, 1.1, .85, 28)
    add(o, rod(arm, .9), rod(blade, .85), G.sweep(np.stack([c0 + n0 * .6, c0 - n0 * .6, c0 - n0 * 1.35]), np.cross(np.stack([n0] * 3), a), 4.0, .45, .45))
    u = unit(np.cross(a, [0, 0, 1.0]))
    common(o, prism([(-40, -40), (40, -40), (40, 40), (-40, 40)], (c0, u, np.cross(a, u), a), -WIPER_T / 2, WIPER_T / 2))
    return o, a


WIPER_T = 1.0
WIPER_AT = (3.637, .375)                                         # 軸の (d, |y|)


def wiper_hole(F, L):
    pt = L.sh.top([WIPER_AT])
    return cyl(F.pos(pt)[0], F.nor(pt)[0], .75, -1.5, 1, seg=20)
