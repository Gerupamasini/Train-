"""連結器カバーと連結器の動き（glTF のアニメーション）。

動きは Blender の NLA トラックに置き、同じ名前のトラックを 1 本のアニメーションとして書き出す。
  Couplers  編成の両端のカバーが開き、連結器が出る
  Couple    16 両編成だけ: 離れて止まっている 2 編成がカバーを開き、連結器を出し、近づいて連結する
時間の割合は推定（実車の動きの時間は資料がない）。
"""
import bpy
import numpy as np
from mathutils import Matrix

import coupler as C

FPS = 30
OPEN, REACH = (0.0, 3.0), (2.4, 4.4)                       # カバーが開く時間、連結器が出る時間 [秒]
APART, CLOSE = 12.0, (4.8, 10.0)                           # 連結の前の間隔 [m]、近づく時間


def ease(t, a, b):
    """a〜b 秒で 0 から 1 へなめらかに"""
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def approach(t):
    """近づく編成の残りの距離の割合。ゆっくり動き出し、連結の直前はさらに遅い"""
    u = np.clip((t - CLOSE[0]) / (CLOSE[1] - CLOSE[0]), 0, 1)
    return (1 - u * u * (3 - 2 * u)) ** 1.35


def bake(o, track, matrices):
    """1 フレームごとの置き方を、o の NLA トラックにする"""
    o.rotation_mode = "QUATERNION"
    ad = o.animation_data or o.animation_data_create()
    act = bpy.data.actions.new(f"{track}_{o.name}")
    slot = act.slots.new("OBJECT", o.name)
    curves = act.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True).fcurves
    loc, rot = np.array([m.to_translation() for m in matrices]), np.array([m.to_quaternion() for m in matrices])
    for path, v in (("location", loc), ("rotation_quaternion", rot)):
        for i in range(v.shape[1]):
            fc = curves.new(path, index=i)
            fc.keyframe_points.add(len(v))
            fc.keyframe_points.foreach_set("co", np.stack([np.arange(len(v)), v[:, i]], 1).ravel())
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"
            fc.update()
    tr = ad.nla_tracks.new()
    tr.name = track
    st = tr.strips.new(track, 0, act)
    st.action_slot, st.extrapolation = slot, "NOTHING"
    ad.use_nla = False                                     # ふだんは静止の姿。書き出しが、動きを読む間だけ使う


def heads(parts, track, seconds):
    """1 つの先頭部: parts = {"CoverL": オブジェクト, "CoverR": …, "Coupler": …}"""
    t = np.arange(int(seconds * FPS) + 1) / FPS
    k, r = ease(t, *OPEN), ease(t, *REACH)
    bake(parts["CoverL"], track, [C.cover_matrix(q) for q in k])
    bake(parts["CoverR"], track, [C.cover_matrix(q, True) for q in k])
    bake(parts["Coupler"], track, [C.coupler_matrix(q) for q in r])


def approach_unit(o, track, m):
    """2 本目の編成が、離れた所から連結する位置 m まで近づく"""
    t = np.arange(int(CLOSE[1] * FPS) + 1) / FPS
    bake(o, track, [Matrix.Translation((APART * q, 0, 0)) @ m for q in approach(t)])
    o.matrix_local = m


def pose(parts, opened):
    """静止しているときの姿"""
    k = 1.0 if opened else 0.0
    for n, m in (("CoverL", C.cover_matrix(k)), ("CoverR", C.cover_matrix(k, True)), ("Coupler", C.coupler_matrix(k))):
        parts[n].matrix_local = m
