"""Photo comparison (STEP 4): recover the camera of a reference photo from
model points picked in it, draw the model from that camera over the photo,
and render it in Cycles from the same viewpoint and field of view.

  python3 blender/mk45/photo.py <photo key> <refs dir> <out dir> [--render]

For each photo, PHOTOS lists named model points (model vertices or spec
points, millimetres) and the pixel where each one is seen.  The camera
(focal length, rotation, position; principal point at the image centre) is
fitted by Levenberg-Marquardt.  With more points than unknowns, what is left
over (the reprojection residual) measures how far the model's shape departs
from the photo, point by point.

Outputs: <key>_edges.jpg (model feature lines over the photo, residual
arrows), <key>_render.png (Cycles render from the fitted camera, with
--render), <key>_pair.jpg (photo | render) and <key>_fit.json.
"""
import json
import math
import os
import sys

import bpy  # noqa: F401  (registers bmesh)
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import spec as S  # noqa: E402

LV_TOP, LV_BOT = S.M4_LOUVER["z1"], S.M4_LOUVER["z0"]
LV_Y = S.M4_LOUVER["half"]


def m4(name, side):
    """Spec point of the Mod 4 shield, side 'L' (port) or 'R' (starboard)."""
    x, y, z = S.M4_PTS[name]
    return (x, y if side == "L" else -y, z)


def lv(y, z):
    """Louver door corner on the front lower face (6 mm proud)."""
    x0, _, z0 = S.M4_PTS["b_front"]
    xs, _, zs = S.M4_PTS["f_slot"]
    k = (x0 - xs) / (zs - z0)
    return (x0 - (z - z0) * k + 6.0, y, z)


def m4_door(xe, ze, side):
    import shield4
    return (xe, shield4.side_y(ze) * (1 if side == "L" else -1), ze)


MUZZLE4 = (S.M4["muzzle"], 0.0, S.ELEV_Z)

# photo key: file (in refs dir), variant, [(label, point mm, (u, v) px)]
PHOTOS = {
    "J1_kumano": {
        "file": "wm/kumano_rf_01.jpg", "variant": "mod4", "public": False, "light": "overcast",
        "points": [
            ("roof rear corner R", lambda: m4("t_rear", "R"), (190.0, 89.0)),
            ("side top rear R", lambda: m4("s_rear", "R"), (170.0, 117.5)),
            ("side top front R", lambda: m4("s_front", "R"), (285.0, 135.0)),
            ("front bend R", lambda: m4("f_mid", "R"), (360.0, 390.0)),
            ("front bend L", lambda: m4("f_mid", "L"), (533.3, 380.0)),
            ("port floor R", lambda: m4("f_slot", "R"), (397.5, 352.5)),
            ("port floor L", lambda: m4("f_slot", "L"), (485.0, 347.5)),
            ("louver top R", lambda: lv(-LV_Y, LV_TOP), (392.7, 376.7)),
            ("louver top L", lambda: lv(LV_Y, LV_TOP), (503.3, 376.0)),
            ("louver bottom R", lambda: lv(-LV_Y, LV_BOT), (400.0, 480.0)),
            ("louver bottom L", lambda: lv(LV_Y, LV_BOT), (510.0, 479.0)),
            ("door top front R", lambda: m4_door(S.M4_DOOR["x1"], S.M4_DOOR["z1"], "R"), (246.5, 276.5)),
            ("door bottom front R", lambda: m4_door(S.M4_DOOR["x1"], S.M4_DOOR["z0"], "R"), (206.5, 472.5)),
            ("muzzle", lambda: MUZZLE4, (839.0, 337.0), "gun"),
        ],
    },
    # USN Mod 4 (USS Gridley DDG 101) from the bridge, the mount trained to
    # starboard, so its starboard side faces the camera; public domain
    # (seaforces Mk-45-gun-041, US Navy photo)
    # USN Mod 4 (DDG-101), mount trained to starboard: the visible side is the
    # mount's starboard side.  Close wide-angle shot.  The fit is NOT
    # consistent: rms 12-16 px (50-260 mm per point) whatever is tried (free
    # principal point, radial k1, aspect 0.85-1.15, leaving out any one point,
    # outline points only).  The same rear and slot points fit J1 within 2-4 px
    # and the drawing within 25 mm, so this photo is used for qualitative
    # checks only (door, louver, port and boot positions).
    "U1_gridley041": {
        "file": "sf/Mk-45-gun-041.jpg", "variant": "mod4", "public": True, "light": "overcast",
        "cam0": (3.0, -26.0, 11.0), "target0": (1.0, 0.0, 1.6), "f0": 4500.0, "qualitative": True,
        "points": [
            ("roof rear corner R", lambda: m4("t_rear", "R"), (170.0, 307.5)),
            ("side top rear R", lambda: m4("s_rear", "R"), (225.0, 350.0)),
            ("rear knuckle R", lambda: m4("k_rear", "R"), (143.0, 460.0)),
            ("roof slot back R", lambda: m4("t_slot", "R"), (440.7, 312.3)),
            ("roof slot back L", lambda: m4("t_slot", "L"), (485.0, 291.7)),
            ("port floor R", lambda: m4("f_slot", "R"), (723.3, 573.3)),
            ("port floor L", lambda: m4("f_slot", "L"), (763.3, 540.7)),
            ("louver top R", lambda: lv(-LV_Y, LV_TOP), (731.7, 609.3)),
            ("louver bottom R", lambda: lv(-LV_Y, LV_BOT), (768.3, 722.7)),
            ("door top rear R", lambda: m4_door(S.M4_DOOR["x0"], S.M4_DOOR["z1"], "R"), (369.0, 530.5)),
            ("door top front R", lambda: m4_door(S.M4_DOOR["x1"], S.M4_DOOR["z1"], "R"), (532.0, 532.5)),
            ("door bottom rear R", lambda: m4_door(S.M4_DOOR["x0"], S.M4_DOOR["z0"], "R"), (365.0, 767.0)),
            ("door bottom front R", lambda: m4_door(S.M4_DOOR["x1"], S.M4_DOOR["z0"], "R"), (529.0, 769.0)),
            ("muzzle", lambda: MUZZLE4, (1604.0, 376.0), "gun"),
        ],
    },
}


# ---------------------------------------------------------------------------
# camera model
# ---------------------------------------------------------------------------

def rodrigues(r):
    th = np.linalg.norm(r)
    if th < 1e-12:
        return np.eye(3)
    k = r / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def look_at(C, T):
    """World->camera rotation for a camera at C looking at T (Blender: -Z
    forward, +Y up)."""
    f = np.asarray(T, float) - np.asarray(C, float)
    f /= np.linalg.norm(f)
    up = np.array([0.0, 0.0, 1.0])
    x = np.cross(f, up)
    x /= np.linalg.norm(x)
    y = np.cross(x, f)
    return np.stack([x, y, -f])          # rows: camera axes in world


def mat_to_rvec(R):
    th = math.acos(max(-1.0, min(1.0, (np.trace(R) - 1) / 2)))
    if th < 1e-9:
        return np.zeros(3)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(th))
    return v * th


def project(params, P, cx, cy, k1=0.0):
    """Pinhole projection; k1: radial distortion (r in units of the focal
    length)."""
    f, rv, C = params[0], params[1:4], params[4:7]
    R = rodrigues(rv)
    Pc = (P - C) @ R.T
    z = -Pc[:, 2]
    a, b = Pc[:, 0] / z, Pc[:, 1] / z
    if k1:
        d = 1.0 + k1 * (a * a + b * b)
        a, b = a * d, b * d
    return np.stack([cx + f * a, cy - f * b], axis=1), z


def elevate(P, elev_deg):
    """Points (metres) on the elevating mass raised by elev_deg about the
    trunnion axis (Y, at X 0, Z ELEV_Z)."""
    e = math.radians(elev_deg)
    zc = S.ELEV_Z / 1000.0
    Q = np.array(P, float).copy()
    x, z = Q[:, 0].copy(), Q[:, 2] - zc
    Q[:, 0] = x * math.cos(e) - z * math.sin(e)
    Q[:, 2] = zc + x * math.sin(e) + z * math.cos(e)
    return Q


def fit(P, uv, size, C0, T0, f0, gun=None, e0=0.0, free_pp=False, dist=False):
    """Levenberg-Marquardt fit of the camera (log focal length, rotation
    vector, position).  With a mask `gun`, those points are on the
    elevating mass and the barrel elevation (deg) is fitted as well.  With
    free_pp the principal point is fitted too (for a cropped photo).
    Returns ({f, rvec, C, elev, cx, cy}, residuals in px)."""
    gun = np.zeros(len(P), bool) if gun is None else np.asarray(gun, bool)
    with_e = bool(gun.any())
    # the focal length is fitted as its logarithm so that it stays positive
    p = [math.log(f0)] + list(mat_to_rvec(look_at(C0, T0))) + list(C0)
    i_e = len(p) if with_e else None
    if with_e:
        p.append(e0)
    i_pp = len(p) if free_pp else None
    if free_pp:
        p += [0.0, 0.0]                          # offset from the image centre, in units of 100 px
    i_k = len(p) if dist else None
    if dist:
        p.append(0.0)
    p = np.array(p, float)
    lam = 1e-3

    def unpack(q):
        d = {"f": math.exp(min(max(q[0], 3.0), 12.0)), "rvec": q[1:4], "C": q[4:7],
             "elev": q[i_e] if with_e else 0.0, "cx": size[0] / 2.0, "cy": size[1] / 2.0,
             "k1": q[i_k] if dist else 0.0}
        if free_pp:
            d["cx"] += 100.0 * q[i_pp]
            d["cy"] += 100.0 * q[i_pp + 1]
        return d

    def res(q):
        d = unpack(q)
        Q = P
        if with_e:
            Q = P.copy()
            Q[gun] = elevate(P[gun], d["elev"])
        uvp, z = project(np.concatenate([[d["f"]], d["rvec"], d["C"]]), Q, d["cx"], d["cy"], d["k1"])
        r = (uvp - uv).ravel()
        if (z <= 0).any():                       # behind the camera: reject
            r = r + 1e6
        return r

    r = res(p)
    for _ in range(400):
        J = np.zeros((len(r), len(p)))
        for j in range(len(p)):
            d = np.zeros(len(p))
            d[j] = 1e-6 * max(1.0, abs(p[j]))
            J[:, j] = (res(p + d) - r) / d[j]
        A = J.T @ J
        g = J.T @ r
        while True:
            step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -g)
            r2 = res(p + step)
            if r2 @ r2 < r @ r:
                p, r = p + step, r2
                lam = max(lam / 3, 1e-9)
                break
            lam *= 4
            if lam > 1e9:
                break
        if np.linalg.norm(step) < 1e-10 or lam > 1e9:
            break
    return unpack(p), res(p).reshape(-1, 2)


# ---------------------------------------------------------------------------
# model edges seen from the camera (z-buffered)
# ---------------------------------------------------------------------------

def model_mesh(variant, elev=0.0):
    import bpy
    import build as B
    parts, cols, mats, piv = B.build(variant)
    B.pose(piv, 0.0, elev)
    dg = bpy.context.evaluated_depsgraph_get()
    V, F, E = [], [], []
    off = 0
    for o in parts.values():
        if o.type != "MESH":
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        mw = np.array(o.matrix_world)
        co = np.array([v.co for v in me.vertices])
        co = (np.c_[co, np.ones(len(co))] @ mw.T)[:, :3]
        V.append(co)
        F.append(np.array([t.vertices for t in me.loop_triangles]) + off)
        # feature edges: dihedral > 25 deg or open edges
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        for e in bm.edges:
            lf = e.link_faces
            if len(lf) != 2 or lf[0].normal.angle(lf[1].normal, 0.0) > math.radians(25):
                E.append((e.verts[0].index + off, e.verts[1].index + off))
        bm.free()
        off += len(co)
        o.evaluated_get(dg).to_mesh_clear()
    return np.concatenate(V), np.concatenate(F), np.array(E), parts


def zbuffer(Vs, z, F, size):
    W, H = size
    zb = np.full((H, W), np.inf)
    for a, b, c in F:
        pa, pb, pc = Vs[a], Vs[b], Vs[c]
        x0 = int(max(0, math.floor(min(pa[0], pb[0], pc[0]))))
        x1 = int(min(W - 1, math.ceil(max(pa[0], pb[0], pc[0]))))
        y0 = int(max(0, math.floor(min(pa[1], pb[1], pc[1]))))
        y1 = int(min(H - 1, math.ceil(max(pa[1], pb[1], pc[1]))))
        if x1 < x0 or y1 < y0 or min(z[a], z[b], z[c]) <= 0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (pb[1] - pc[1]) * (pa[0] - pc[0]) + (pc[0] - pb[0]) * (pa[1] - pc[1])
        if abs(d) < 1e-12:
            continue
        w0 = ((pb[1] - pc[1]) * (xs - pc[0]) + (pc[0] - pb[0]) * (ys - pc[1])) / d
        w1 = ((pc[1] - pa[1]) * (xs - pc[0]) + (pa[0] - pc[0]) * (ys - pc[1])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        zz = w0 * z[a] + w1 * z[b] + w2 * z[c]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        upd = m & (zz < sub)
        sub[upd] = zz[upd]
    return zb


def silhouette_edges(V, F, C):
    """Edges between a front- and a back-facing triangle."""
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    front = np.einsum("ij,ij->i", n, C - V[F[:, 0]]) > 0
    ed = {}
    for i, (a, b, c) in enumerate(F):
        for u, v in ((a, b), (b, c), (c, a)):
            k = (min(u, v), max(u, v))
            ed.setdefault(k, []).append(front[i])
    return np.array([k for k, f in ed.items() if len(f) == 2 and f[0] != f[1]])


def draw_edges(img, V, z, zb, edges, color, width=2, tol=0.03):
    d = ImageDraw.Draw(img)
    H, W = zb.shape
    for a, b in edges:
        n = int(max(2, np.hypot(*(V[b] - V[a])) / 2))
        t = np.linspace(0, 1, n)
        pts = V[a] + (V[b] - V[a]) * t[:, None]
        zz = z[a] + (z[b] - z[a]) * t
        vis = []
        for (x, y), zv in zip(pts, zz):
            xi, yi = int(x), int(y)
            ok = 0 <= xi < W and 0 <= yi < H and zv > 0
            if ok:
                nb = zb[max(0, yi - 1):yi + 2, max(0, xi - 1):xi + 2]
                ok = zv <= nb.min() + tol + 2e-4 * zv
            vis.append(ok)
        seg = []
        for p, ok in zip(pts, vis):
            if ok:
                seg.append(tuple(p))
            elif len(seg) > 1:
                d.line(seg, fill=color, width=width)
                seg = []
            else:
                seg = []
        if len(seg) > 1:
            d.line(seg, fill=color, width=width)


def main(key, refs, outdir, render=False):
    cfg = PHOTOS[key]
    os.makedirs(outdir, exist_ok=True)
    photo = Image.open(os.path.join(refs, cfg["file"])).convert("RGB")
    size = photo.size
    names = [p[0] for p in cfg["points"]]
    P = np.array([p[1]() for p in cfg["points"]], float) / 1000.0
    uv = np.array([p[2] for p in cfg["points"]], float)
    # points on the elevating mass (muzzle ...) are tagged "gun"; the barrel
    # elevation is fitted with the camera
    on_gun = np.array([len(p) > 3 and p[3] == "gun" for p in cfg["points"]])
    C0 = np.array(cfg.get("cam0", (9.0, -7.5, 3.5)))
    T0 = np.array(cfg.get("target0", (1.0, 0.0, 1.8)))
    free_pp = cfg.get("free_pp", False)
    dist = cfg.get("distortion", False)
    cam, res = fit(P, uv, size, C0, T0, cfg.get("f0", size[0] * 1.5), on_gun, free_pp=free_pp, dist=dist)
    rms = float(np.sqrt((res ** 2).sum(axis=1).mean()))
    if rms > 10.0:
        # the first guess fell into a wrong minimum: restart from cameras
        # spread round the mount (azimuth, elevation, distance) and keep the
        # best
        best = (rms, cam, res) if math.exp(3.05) < cam["f"] < math.exp(11.95) else (1e9, cam, res)
        for az in range(0, 360, 30):
            for el in (5, 20, 35):
                for rng in (8.0, 15.0, 35.0, 80.0):
                    a, e = math.radians(az), math.radians(el)
                    C = T0 + rng * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
                    for f0 in (size[0] * 0.6, size[0] * 1.2, size[0] * 3.0, size[0] * 8.0):
                        try:
                            cr, rr = fit(P, uv, size, C, T0, f0, on_gun, free_pp=free_pp, dist=dist)
                        except (np.linalg.LinAlgError, OverflowError, ValueError):
                            continue
                        r = float(np.sqrt((rr ** 2).sum(axis=1).mean()))
                        # a focal length stuck at the clamp of the log-f
                        # parameter is not a camera
                        if not math.exp(3.05) < cr["f"] < math.exp(11.95):
                            continue
                        if r < best[0]:
                            best = (r, cr, rr)
        rms, cam, res = best
    elev, cx, cy, k1 = float(cam["elev"]), float(cam["cx"]), float(cam["cy"]), float(cam["k1"])
    params = np.concatenate([[cam["f"]], cam["rvec"], cam["C"]])
    if on_gun.any():
        print(f"[photo] {key}: barrel elevation {elev:.2f} deg (fitted with the camera)")
        P = P.copy()
        P[on_gun] = elevate(P[on_gun], elev)
    if dist:
        print(f"[photo] {key}: radial distortion k1 = {k1:+.3f}")
    if free_pp:
        print(f"[photo] {key}: principal point ({cx:.0f}, {cy:.0f}) px, image centre ({size[0] / 2:.0f}, "
              f"{size[1] / 2:.0f})")
    f = params[0]
    print(f"[photo] {key}: f = {f:.0f} px, camera at {params[4:7].round(3)}, rms {rms:.2f} px")
    if cfg.get("qualitative"):
        print(f"[photo] {key}: qualitative only (the points do not fit one camera; see PHOTOS)")
    # scale: px per mm at the gunhouse (for the residual in mm)
    _, zc = project(params, P, cx, cy, k1)
    mm_per_px = zc / f * 1000.0
    rows = []
    for nm, r, s, g in zip(names, res, mm_per_px, on_gun):
        rows.append({"point": nm, "du": float(r[0]), "dv": float(r[1]), "px": float(np.hypot(*r)),
                     "mm": float(np.hypot(*r) * s), "on_gun": bool(g)})
        print(f"   {nm:24s} {np.hypot(*r):5.1f} px  ~{np.hypot(*r) * s:5.0f} mm")
    # edges over the photo
    V, F, E, parts = model_mesh(cfg["variant"], elev)
    Vs, z = project(params, V, cx, cy, k1)
    zb = zbuffer(Vs, z, F, size)
    C = params[4:7]
    sil = silhouette_edges(V, F, C)
    img = photo.copy()
    img = Image.blend(img, Image.new("RGB", size, (255, 255, 255)), 0.25)
    draw_edges(img, Vs, z, zb, E, (0, 90, 255), 1)
    draw_edges(img, Vs, z, zb, sil, (255, 0, 0), 2)
    d = ImageDraw.Draw(img)
    pr, _ = project(params, P, cx, cy, k1)
    for (u, v), (pu, pv) in zip(uv, pr):
        d.ellipse((u - 4, v - 4, u + 4, v + 4), outline=(0, 160, 0), width=2)
        d.line((u, v, pu, pv), fill=(0, 160, 0), width=2)
    img.save(os.path.join(outdir, f"{key}_edges.jpg"), quality=92)
    out = {"key": key, "file": cfg["file"], "focal_px": float(f), "camera_m": params[4:7].tolist(),
           "rvec": params[1:4].tolist(), "rms_px": rms, "elevation_deg": elev, "principal_point": [cx, cy], "k1": k1,
           "qualitative": bool(cfg.get("qualitative", False)), "points": rows}
    with open(os.path.join(outdir, f"{key}_fit.json"), "w") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
    if render:
        render_from(params, size, cfg["variant"], os.path.join(outdir, f"{key}_render.png"),
                    light=cfg.get("light", "sun"), pp=(cx, cy))
        r = Image.open(os.path.join(outdir, f"{key}_render.png")).convert("RGB")
        pair = Image.new("RGB", (size[0] * 2, size[1]), "white")
        pair.paste(photo, (0, 0))
        pair.paste(r, (size[0], 0))
        pair.save(os.path.join(outdir, f"{key}_pair.jpg"), quality=92)
    return out


def render_from(params, size, variant, path, samples=48, light="sun", pp=None):
    """Cycles render of the model from the fitted camera, under the sky of
    the photo ("overcast": CIE overcast sky, no sun)."""
    import bpy
    from mathutils import Matrix, Vector
    import scene
    if bpy.data.objects.get("Cam_front34_stbd") is None:
        scene.setup()
    if light == "overcast":
        scene.setup_overcast()
    f, rv, C = params[0], params[1:4], params[4:7]
    R = rodrigues(rv)
    cam = bpy.data.objects["Cam_front34_stbd"]
    cam.data.type = "PERSP"
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    cam.data.lens = f * 36.0 / size[0]
    # principal point away from the image centre (cropped photo): lens shift,
    # in units of the larger image side
    cx, cy = pp if pp is not None else (size[0] / 2, size[1] / 2)
    cam.data.shift_x = (size[0] / 2 - cx) / max(size)
    cam.data.shift_y = (cy - size[1] / 2) / max(size)
    m = Matrix([list(R.T[i]) for i in range(3)])
    cam.matrix_world = Matrix.Translation(Vector(C)) @ m.to_4x4()
    sc = bpy.context.scene
    scene.setup_render(samples, size[0], size[1])
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], a[2], render="--render" in a)
