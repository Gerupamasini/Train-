"""駅のホーム、分岐器のはじめの向き、信号（列車を待たせる所と、開く進路）、はじめに走っている列車。

信号は、実物の配置ではなく、自動運転の列車どうしが行き違えなくなったり、同じホームに入ろうとしたりしないためのもの。
  signal = {id, edge, s, dir, routes: [{stop, clear: [[線路, 始め, 終わり], ...], set: [[節点, 側, 線路], ...]}, ...]}
列車は、先の信号に近づくと、上から順に「自分の停車・通過に合い、clear にほかの列車がいない」進路を選んで開き、set のとおり分岐器を切り替える。
"""
import numpy as np

from builder import CENTER, S0
from line import edge_at


class Ops:
    def __init__(self, B, net):
        self.B, self.net, self.L = B, net, B.lines
        self.st = {}

    def at(self, k, s, d=0.0):
        """下り線の距離 s・横の位置 d の真横の、線 k の距離。"""
        return self.L[k].near(*self.B.pt(s, d))[0]

    def clear(self, k, a, b):
        """線 k の a〜b（線の距離）を、線路ごとの範囲にする。"""
        a, b = sorted((max(a, 0.0), min(b, self.L[k].L)))
        return [[e, round(max(a, p) - p, 1), round(min(b, q) - p, 1)] for p, q, e in self.L[k].edges if q > a + .01 and p < b - .01]

    def sw(self, k, name, side, to, last=False):
        """線 k の印 name の節点を、side 側の線 to へ向ける。to が k なら直進。"""
        l = self.L[k]
        n = l.ids[name]
        if to == k:
            s = l.marks[name]
            e = next(e for p, q, e in l.edges if abs((p if side > 0 else q) - s) < 1e-6)
        else:
            e = self.L[to].edges[-1 if last else 0][2]
        return [n, side, e]

    def throw(self, *a, **k):
        n, side, e = self.sw(*a, **k)
        self.net.nodes[n]["sw"][str(side)] = e

    def signal(self, k, s, d, routes):
        """線 k の距離 s に、d の向きの列車への信号を置く。"""
        e, u = edge_at(self.L[k], s)
        self.net.signals.append(dict(id=self.net._id("g"), edge=e, s=round(u, 1), dir=d, routes=routes))

    def station(self, k, s, name, length, side, d=0.0, **o):
        """s: 下り線の距離、または (x, z)。side: 線路の向きから見たホームの側。"""
        l = self.L[k]
        u = self.at(k, s, d) if np.isscalar(s) else l.near(*s)[0]
        e, v = edge_at(l, u)
        i = self.net._id("s")
        self.net.stations.append(dict(id=i, edge=e, s=round(v, 2), len=length, side=side, name=name, **o))
        self.st[f"{name} {k}"] = (e, round(v, 2))
        return u

    def way(self, name, k, side_line, n, d, c, half=235.0, dep=600.0):
        """相対式・島式の駅の、片方向の信号。k: 本線、side_line: 副本線、n: 分岐器の印の頭、d: 進む向き。"""
        a, b = (n + "a", n + "b") if d > 0 else (n + "b", n + "a")
        M, L = self.L[k], self.L[side_line]
        sa, sb = M.marks[a], M.marks[b]
        stop = dict(stop=name, clear=self.clear(side_line, 0, L.L), set=[self.sw(k, a, d, side_line, last=d < 0)])
        go = dict(clear=self.clear(k, sa, sb), set=[self.sw(k, a, d, k)])
        self.throw(k, a, d, side_line, last=d < 0)
        self.signal(k, sa - d * 150, d, [stop, go])
        self.signal(side_line, c + d * half, d, [dict(clear=self.clear(k, sa + d * 5, sb + d * dep), set=[])])


def operate(B, net):
    O = Ops(B, net)
    L = B.lines
    # ---- 途中の駅 ----
    for name, k, l, n, d, side in (("本庄早稲田", "D", "H1", "本庄早稲田 H1", 1, -1), ("本庄早稲田", "U", "H2", "本庄早稲田 H2", -1, 1), ("熊谷", "D", "K1", "熊谷 K1", 1, -1), ("熊谷", "U", "K2", "熊谷 K2", -1, 1),
                                   ("上毛高原", "D", "J1", "上毛高原 J1", 1, -1), ("上毛高原", "U", "J2", "上毛高原 J2", -1, 1), ("長岡", "D", "N1", "長岡 N1", 1, -1), ("長岡", "U", "N2", "長岡 N2", -1, 1),
                                   ("燕三条", "D", "T1", "燕三条 T1", 1, -1), ("燕三条", "U", "T2", "燕三条 T2", -1, 1)):
        u = O.station(l, CENTER[name], name, 410, side, own=True)
        O.way(name, k, l, n, d, u)
    O.station("K3", CENTER["熊谷"], "熊谷", 410, -1, d=22.0, own=True), O.station("T3", CENTER["燕三条"], "燕三条", 300, -1, d=20.0, own=True)
    # 高崎。下りは 12番線（A1）、上りは渡り線から 13番線（B1）
    c = CENTER["高崎"]
    u = O.station("A1", c, "高崎", 410, -1, own=True)
    O.station("A0", c, "高崎", 410, 1, d=-18, own=True), O.station("B0", c, "高崎", 410, -1, d=22, own=True)
    O.way("高崎", "D", "A1", "高崎 A1", 1, u)
    v = O.station("B1", c, "高崎", 410, 1, d=8.8, own=True)
    U, B1, t2 = L["U"], L["B1"], L["t2"]
    sb, sa = U.marks["高崎 t2b"], U.marks["高崎 13番線・北陸上りa"]
    on = O.sw("U", "高崎 t2b", -1, "t2", last=True)
    O.net.nodes[on[0]]["sw"]["-1"] = on[2]
    O.signal("U", sb + 150, -1, [dict(stop="高崎", clear=O.clear("t2", 0, t2.L) + O.clear("B1", 0, B1.marks["高崎 t2a"]), set=[on]),
                                 dict(clear=O.clear("U", sa, sb), set=[O.sw("U", "高崎 t2b", -1, "U")])])
    O.signal("B1", v - 235, -1, [dict(clear=O.clear("U", sa - 600, sb - 5), set=[])])
    # 越後湯沢・浦佐
    P = 29720
    for name, k, l, n, d, side, s in (("越後湯沢", "D", "W1", "12番線", 1, -1, -34), ("越後湯沢", "U", "E1", "13番線", -1, 1, -34), ("浦佐", "D", "Wu", "浦佐 11番線", 1, -1, P), ("浦佐", "U", "Eu", "浦佐 12番線", -1, 1, P)):
        u = O.station(l, s, name, 420, side, own=True)
        O.way(name, k, l, n, d, u)
    O.station("G1", -34, "越後湯沢", 420, 1, d=-17, own=True), O.station("G2", -34, "越後湯沢", 420, -1, d=22, own=True)
    O.station("G1", (-888, -1601), "ガーラ湯沢", 300, 1, own=True, turn=1), O.station("G2", (-888, -1601), "ガーラ湯沢", 300, -1, own=True, turn=1)
    omiya(O), niigata(O)
    # 上越線
    local = [("石打", (-493, -5916), 90), ("塩沢", (3417, -11725), 120), ("六日町", (5864, -14580), 150)]
    O.station("Dn", (14, -28), "越後湯沢", 150, 1, own=True), O.station("n2", (22, -28), "越後湯沢", 150, -1, own=True)
    O.station("n3", (28, -36), "越後湯沢", 140, 1, own=True), O.station("Un", (10, -72), "越後湯沢", 140, -1, own=True)
    for name, p, n in local:
        O.station("Dn", p, name, n, -1), O.station("Un", p, name, n, 1)
    O.station("Dn", (9990, -25705), "浦佐", 170, -1), O.station("Un", (10010, -25705), "浦佐", 170, 1)
    return trains(O)


def omiya(O):
    """大宮。上りの列車は 13番線か 15番線に着き、駅の南の引上線で折り返して、16番線から下りになる。"""
    c, L = CENTER["大宮"], O.L
    for k, d, side in (("D", 0, 1), ("KD", 10.7, -1), ("LD", 17.0, 1), ("M4", 31.1, -1), ("KU", 35.6, 1), ("Us", 51.1, -1)):
        O.st[k] = O.station(k, c, "大宮", 410, side, d=d, own=True)
    Us, KU, KD, LD, M4, D = (L[k] for k in ("Us", "KU", "KD", "LD", "M4", "D"))
    m = lambda k, n: L[k].marks[f"大宮 {n}"]
    far = O.at("Us", c + 900, 14)
    O.signal("Us", far, -1, [
        dict(stop="大宮", clear=O.clear("Us", O.st["Us"] - 260, far - 5), set=[O.sw("Us", "大宮 渡り線 o8a", 1, "Us"), O.sw("Us", "大宮 渡り線 o7b", -1, "Us"), O.sw("Us", "大宮 渡り線 o3b", -1, "Us")]),
        dict(stop="大宮", clear=O.clear("Us", m("Us", "渡り線 o3b"), far - 5) + O.clear("o3", 0, 999) + O.clear("KU", m("KU", "15番線a"), m("KU", "渡り線 o3a")) + O.clear("M4", O.st["M4"] - 260, 9999),
             set=[O.sw("Us", "大宮 渡り線 o7b", -1, "Us"), O.sw("Us", "大宮 渡り線 o3b", -1, "o3", last=True), O.sw("KU", "大宮 15番線b", -1, "M4", last=True)])])
    # 引上線へ
    lead = m("Us", "16番線a")
    north = O.sw("Us", "大宮 16番線a", 1, "LD")
    O.signal("Us", O.st["Us"] - 235, -1, [dict(clear=O.clear("Us", 0, O.st["Us"] - 235), set=[north])])
    O.signal("M4", O.st["M4"] - 235, -1, [dict(clear=O.clear("M4", 0, O.st["M4"] - 235) + O.clear("KU", 0, m("KU", "15番線a")) + O.clear("Us", 0, m("Us", "14番線・東北上りa")), set=[north])])
    O.signal("Us", lead - 60, 1, [dict(stop="大宮", clear=O.clear("LD", 0, O.st["LD"] + 260), set=[north])])
    # 下りの出発
    a, b = m("KD", "渡り線 o2a"), m("D", "渡り線 o2b")
    O.signal("LD", O.st["LD"] + 235, 1, [dict(clear=O.clear("LD", O.st["LD"] + 240, 9999) + O.clear("KD", m("KD", "16番線b"), a) + O.clear("o2", 0, 999) + O.clear("D", b, b + 900),
                                              set=[O.sw("KD", "大宮 渡り線 o2a", 1, "o2"), O.sw("D", "大宮 渡り線 o5a", 1, "D")])])
    for k, n in (("D", "17番線・東北下り"), ("D", "渡り線 o1"), ("D", "渡り線 o5"), ("KD", "17番線と引上線"), ("KD", "渡り線 o6"), ("Us", "14番線・東北上り"), ("KU", "15番線"), ("KU", "渡り線 o3"), ("KU", "渡り線 o7")):
        O.throw(k, f"大宮 {n}a", 1, k)
    for k, n in (("Us", "渡り線 o3"), ("Us", "渡り線 o7"), ("KU", "渡り線 o4"), ("KU", "渡り線 o8"), ("KU", "15番線"), ("KD", "渡り線 o1"), ("KD", "渡り線 o5"), ("KD", "16番線"), ("D", "渡り線 o2"), ("D", "渡り線 o6")):
        O.throw(k, f"大宮 {n}b", -1, k)
    O.throw("Us", "大宮 16番線a", 1, "LD"), O.throw("KD", "大宮 渡り線 o2a", 1, "o2")


def niigata(O):
    """新潟。下りの列車は 11番線か 12番線に着き、そのホームで折り返して、駅の南の渡り線から上り線に入る。"""
    c, L = CENTER["新潟"], O.L
    for k, d, side in (("I1", -11.1, 1), ("D", 0, -1), ("U", 4.3, 1), ("I4", 17.0, -1)):
        O.st[k] = O.station(k, c, "新潟", 410, side, d=d, own=True, turn=1)
    m = lambda k, n: L[k].marks[f"新潟 {n}"]
    far, sw = O.at("D", c - 1000), m("D", "I1a")
    thr = O.clear("D", far + 5, sw)
    go = O.sw("D", "新潟 g1a", 1, "D")
    O.signal("D", far, 1, [dict(stop="新潟", clear=thr + O.clear("I1", 0, O.st["I1"] + 215), set=[go, O.sw("D", "新潟 I1a", 1, "I1")]),
                           dict(stop="新潟", clear=thr + O.clear("D", sw, O.st["D"] + 215), set=[go, O.sw("D", "新潟 I1a", 1, "D")])])
    out = dict(clear=O.clear("D", m("D", "g2b") - 5, sw) + O.clear("g2", 0, 999) + O.clear("U", m("U", "g2a") - 700, m("U", "g2a")), set=[O.sw("D", "新潟 g2b", -1, "g2", last=True)])
    O.signal("I1", O.st["I1"] - 235, -1, [out])
    O.signal("D", O.st["D"] - 235, -1, [dict(clear=out["clear"] + O.clear("D", sw, O.st["D"] - 235), set=out["set"])])
    for k in ("U", "I4"):
        O.signal(k, O.st[k] - 235, -1, [dict(clear=O.clear("U", m("U", "g2a") - 700, m("U", "I4a")), set=[O.sw("U", "新潟 g1b", -1, "U")])])
    O.throw("U", "新潟 g2a", 1, "U"), O.throw("U", "新潟 I4a", 1, "U"), O.throw("D", "新潟 g1a", 1, "D")


def trains(O):
    """はじめの列車。とき = 途中の一部の駅を通過、たにがわ・各駅停車のとき = すべて停車。"""
    B = O.B
    fast = ["熊谷", "本庄早稲田", "上毛高原"]
    mid = ["本庄早稲田", "上毛高原"]
    out = []

    def run(k, p, d, name, units=8, variant="toki", skip=(), **o):
        if isinstance(p, str):
            e, s = O.st[p]
        else:
            e, s = edge_at(O.L[k], (O.at(k, p, 4.3 if k == "U" else 0)))
        out.append(dict(model="e4", variant=variant, units=units, edge=e, s=round(s, 2), dir=d, auto=True, shuttle=True, service=name, **({"pass": list(skip)} if skip else {}), **o))

    run("LD", "大宮 LD", 1, "とき")
    run("D", -118500, 1, "とき", 16, skip=fast)
    run("D", -77500, 1, "Maxたにがわ", variant="yamabuki")
    run("D", -30200, 1, "とき", skip=mid)
    run("W1", "越後湯沢 W1", 1, "とき")
    run("D", 58200, 1, "とき", 16, "yamabuki", skip=fast)
    run("I1", "新潟 I1", -1, "とき")
    run("U", 89800, -1, "とき", variant="yamabuki", skip=mid)
    run("Eu", "浦佐 Eu", -1, "とき")
    run("U", -28800, -1, "とき", 16, skip=fast)
    run("U", -71800, -1, "Maxたにがわ", variant="yamabuki")
    run("U", -110200, -1, "とき")
    e, s = O.st["ガーラ湯沢 G2"]
    out.append(dict(model="e4", variant="yamabuki", units=8, edge=e, s=s, dir=-1, auto=False, service="たにがわ"))
    e, s = O.st["越後湯沢 Dn"]
    out.append(dict(model="kiha101", variant="kiha100", units=2, edge=e, s=s, dir=1, auto=True, shuttle=True, service="普通"))
    return out
