"""全線の下り本線（大宮の南 → 新潟の先）を 1 本の線形にする。中央の越後湯沢〜浦佐は、駅や高架橋のモデルが乗っているので、もとの値をそのまま使う。

s は越後湯沢駅の中心を 0 とする下り線の距離（新潟の向きが正）。
"""
import json
import os

import numpy as np

import align

HERE = os.path.dirname(os.path.abspath(__file__))
_A = None


def table():
    global _A
    _A = _A or json.load(open(os.path.join(HERE, "alignment.json")))
    return _A


def cut(segs, a, b):
    out, s = [], 0.0
    for L, v0, v1 in segs:
        u, v = max(a - s, 0.0), min(b - s, L)
        if v - u > 1e-6:
            out.append((v - u, v0 + (v1 - v0) * u / L, v0 + (v1 - v0) * v / L))
        s += L
    return out


def mainline():
    """(始点の姿勢, [(L, k0, k1)], S0, S1)"""
    A = table()
    south, north = (tuple(tuple(q) for q in A[k]["segs"] if q[0] > 1e-6) for k in ("south", "north"))
    a, b = A["mid"]
    full = align.curves(A["t0"], 34480.0, A["C"])
    W = align.walk(A["south"]["pose"], south, 25)
    p = (float(W[1][-1]), float(W[2][-1]), float(W[3][-1] - np.pi))
    segs = [(L, -k1, -k0) for L, k0, k1 in south[::-1]] + cut(full, a - A["t0"], b - A["t0"]) + list(north)
    return p, segs, a - sum(q[0] for q in south), b + sum(q[0] for q in north)
