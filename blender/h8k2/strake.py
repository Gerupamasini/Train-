"""Spray-suppression strakes of the H8K2 (波押さえ「かつおぶし」).

A pair of long spindle-shaped ridges on the forebody bottom, between keel
and chine: they start high on the forefoot, close to the keel, and run aft
and outboard towards the chine (H8K front views; Kanoya No.426 bow photos).
Each is a separate part that sits on the hull bottom (its base follows the
bottom surface, so the print part can be glued on).

Section: a low ridge, rounded at the crest, whose half-width and height
swell from the pointed ends to the middle like a dried bonito (鰹節).
"""
import math

import numpy as np

import spec as S
import hull as H
import mk
from geom import P

ST = S.STRAKE


def _bottom(s, y):
    pr = H.params(s)
    t = min(max(y, 0.0) / pr["bc"], 1.0)
    return pr["zk"] + (pr["zc"] - pr["zk"]) * t ** pr["p"]


def _normal(s, y):
    """Outward (downward) normal of the bottom at (s, y >= 0) in (s, y, z)."""
    d = 0.004
    fs = (_bottom(s + d, y) - _bottom(s - d, y)) / (2 * d)
    fy = (_bottom(s, y + d) - _bottom(s, y - d)) / (2 * d)
    n = np.array([fs, fy, -1.0])
    return n / np.linalg.norm(n)


def centre_y(s):
    """Half-width of the strake's crest line at station s."""
    u = (s - ST["s0"]) / (ST["s1"] - ST["s0"])
    t = ST["t0"] + (ST["t1"] - ST["t0"]) * u
    return t * H.params(s)["bc"]


def swell(u):
    """Spindle: 0 at both ends, 1 at the fattest point (a little ahead of mid)."""
    a = ST["fat_at"]
    v = u / a if u < a else 1.0 + (u - a) / (1.0 - a)      # 0..1..2
    return math.sin(0.5 * math.pi * v) ** 0.7 if v <= 1.0 else math.cos(0.5 * math.pi * (v - 1.0)) ** 0.85


def half(s0, s1, n_len=72, n_sec=14, embed=0.0):
    """Port strake: rings (s, y, z) for a closed loft."""
    rings = []
    for i in range(n_len):
        u = i / (n_len - 1)
        u = 0.5 - 0.5 * math.cos(math.pi * u)                  # denser at the tips
        s = s0 + (s1 - s0) * u
        k = max(swell(u), 0.04)
        w = 0.5 * ST["width"] * k
        h = ST["height"] * k
        yc = centre_y(s)
        ring = []
        # base: across the bottom, outboard -> inboard, slightly sunk into the hull
        for j in range(n_sec):
            v = 1.0 - 2.0 * j / (n_sec - 1)
            y = yc + v * w
            z = _bottom(s, y)
            nrm = _normal(s, y)
            ring.append(np.array([s, y, z]) - nrm * embed)
        # crest: inboard -> outboard, rounded ridge along the normal
        for j in range(1, n_sec - 1):
            v = -1.0 + 2.0 * j / (n_sec - 1)
            y = yc + v * w
            z = _bottom(s, y)
            nrm = _normal(s, y)
            prof = (1.0 - abs(v) ** 2.2) ** 0.6
            ring.append(np.array([s, y, z]) + nrm * h * prof)
        rings.append(ring)
    return rings


def build(coll, mat, game=True):
    """Katsuobushi_L (port) and Katsuobushi_R (starboard)."""
    objs = []
    embed = 0.012 if game else 0.0
    rings = half(ST["s0"], ST["s1"], embed=embed)
    for sx, sg in (("L", 1), ("R", -1)):
        rr = []
        for ring in rings:
            pts = [P(q[0], sg * q[1], q[2]) for q in ring]
            rr.append(pts if sg > 0 else list(reversed(pts)))
        o = mk.solid_loft(f"Katsuobushi_{sx}", coll, rr, mat, "fan", "fan", smooth=40.0)
        objs.append(o)
    return objs
