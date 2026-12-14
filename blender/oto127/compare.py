"""Lay the model over reference photographs and the maker's drawing.

  python3 blender/oto127/compare.py <refs dir> <out dir> [name ...]

<refs dir> holds the reference images named in models/oto127/verify/refs.json
(they are not in the repository: see REFERENCES.md for where they come
from).  For each reference the file lists picked image points of features
whose model position is known (FEATURES below), the barrel elevation and the
side of the mount that is seen.  The camera is found in two steps:
  1. orthographic: azimuth / elevation searched on a grid (or fixed), roll,
     scale and shift by least squares;
  2. perspective ("camera": "persp", the default for photographs): position,
     orientation and focal length refined by Levenberg-Marquardt from the
     orthographic start, principal point at the image centre.  Close-range
     photos are only matched this way (the barrel of photo 003 looks 13 %
     short in an orthographic fit).
The model is rendered with that camera at the image size, and three images
are written:
  <name>_overlay.png   reference + model outline (red) + feature marks
  <name>_render.png    the render alone
  <name>_side.png      reference and render side by side
and a residual table (metres) to <out dir>/residuals.json.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build                # noqa: E402
import scene                # noqa: E402
import shell as SH          # noqa: E402
import spec as S            # noqa: E402
from frame import P, from_bl  # noqa: E402

REFS = os.path.join(ROOT, "models", "oto127", "verify", "refs.json")


def muzzle(elev, a=S.MUZZLE_FROM_TRUNNION):
    """Point on the bore axis at distance a from the trunnion."""
    e = math.radians(elev)
    return np.array([S.TRUNNION_F + a * math.cos(e), 0.0, S.TRUNNION_Z + a * math.sin(e)])


def feature(name, side, elev):
    """Model position (gun frame) of a named feature on the seen side."""
    sd = 1.0 if side == "port" else -1.0
    if name == "muzzle":
        return muzzle(elev)
    if name == "brake_start":
        return muzzle(elev, S.MUZZLE_FROM_TRUNNION - S.BRAKE["l"])
    if name == "door":
        return SH.side_point(S.DOOR["f"], S.DOOR["z"], sd)[0]
    if name in ("eye_fwd", "eye_aft"):
        f = S.EYES_F[0] if name == "eye_fwd" else S.EYES_F[1]
        return SH.side_point(f, S.Z_SEAM + S.EYES_DZ, sd)[0]
    if name == "front_low":
        return np.array([S.R_FRONT, 0.0, S.Z_SHELL])
    if name == "bustle_corner":
        return np.array([S.F_REAR, sd * 1.0, S.BUSTLE_BOT[-1][1]])
    if name == "rear_top":
        # top of the vertical rear face (start of the corner ellipse)
        return np.array([S.F_REAR, sd * 1.0, float(SH.z_top(S.F_REAR)) - S.REAR_CORNER_B])
    if name == "seam_rear":
        return np.array([S.F_REAR, sd * 1.0, S.Z_SEAM])
    if name == "vent":
        p, _ = SH.top_point(S.VENT["f"], S.VENT["s"])
        return p + np.array([0, 0, S.VENT["h"]])
    if name.startswith("ladder_top"):
        s = S.LADDER["s"] * (1 if name.endswith("_L") else -1)
        p, _ = SH.top_point(S.LADDER["f_top"], s)
        return p
    if name == "step_top":
        p, _ = SH.side_point(S.STEP["f"], S.STEP["z1"], sd)
        return p
    if name == "trunnion":
        return np.array([S.TRUNNION_F, 0.0, S.TRUNNION_Z])
    if name.startswith("pt:"):
        return np.array([float(v) for v in name[3:].split(",")])
    raise KeyError(name)


# ---------------------------------------------------------------------------
# orthographic camera fit
# ---------------------------------------------------------------------------

def basis(az, el):
    """Viewing direction from azimuth (deg, 0 = looking at the front of the
    mount, 90 = looking at its port side) and elevation (deg, + = from
    above).  Returns right, up, forward (gun frame)."""
    a, e = math.radians(az), math.radians(el)
    # camera position direction (from the mount towards the camera)
    c = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    fwd = -c
    right = np.cross(fwd, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return right, up, fwd


def project(X, az, el):
    r, u, _ = basis(az, el)
    return np.stack([X @ r, X @ u], axis=1)


def fit_similarity(A, B):
    """Least squares B ~ k R A + t (2D).  Returns k, theta, t, rms."""
    ca, cb = A.mean(0), B.mean(0)
    a, b = A - ca, B - cb
    # image y points down: flip b's y so the fit is a proper rotation
    b = b * np.array([1, -1])
    H = a.T @ b
    th = math.atan2(H[0, 1] - H[1, 0], H[0, 0] + H[1, 1])
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    k = np.trace(R @ H) / max((a * a).sum(), 1e-12)
    pred = (k * (R @ a.T)).T * np.array([1, -1]) + cb
    rms = math.sqrt(((pred - B) ** 2).sum(1).mean())
    return k, th, cb - (k * (R @ ca)) * np.array([1, -1]), rms, pred


def solve(model, img, az0, el0, az_rng=25, el_rng=25):
    best = None
    for az in np.arange(az0 - az_rng, az0 + az_rng + 0.01, 1.0):
        for el in np.arange(el0 - el_rng, el0 + el_rng + 0.01, 1.0):
            k, th, t, rms, pred = fit_similarity(project(model, az, el), img)
            if best is None or rms < best[0]:
                best = (rms, az, el, k, th, t, pred)
    rms, az, el = best[:3]
    # refine (inside the given ranges; a range of 0 fixes that angle)
    for step in (0.25, 0.05):
        for az2 in np.arange(max(az - 1, az0 - az_rng), min(az + 1, az0 + az_rng) + 0.001, step):
            for el2 in np.arange(max(el - 1, el0 - el_rng), min(el + 1, el0 + el_rng) + 0.001, step):
                k, th, t, r2, pred = fit_similarity(project(model, az2, el2), img)
                if r2 < best[0]:
                    best = (r2, az2, el2, k, th, t, pred)
        rms, az, el = best[:3]
    return dict(zip(("rms", "az", "el", "k", "roll", "t", "pred"), best))


# ---------------------------------------------------------------------------
# perspective camera
# ---------------------------------------------------------------------------

def _axes(az, el, roll):
    """Camera axes (gun frame): image right, image up (after roll), forward."""
    right, up, fwd = basis(az, el)
    c, s = math.cos(roll), math.sin(roll)
    return c * right - s * up, s * right + c * up, fwd


def persp_project(X, cam, size):
    """Pixel coordinates (y down) and depth of gun-frame points X."""
    r, u, fw = _axes(cam["az"], cam["el"], cam["roll"])
    d = np.asarray(X, float) - cam["C"]
    z = d @ fw
    W, H = size
    px = W / 2 + cam["fpx"] * (d @ r) / z
    py = H / 2 - cam["fpx"] * (d @ u) / z
    return np.stack([px, py], axis=1), z


def _pack(cam):
    return np.array([cam["az"], cam["el"], math.degrees(cam["roll"]), *cam["C"], math.log(cam["fpx"])])


def _unpack(x):
    return {"az": x[0], "el": x[1], "roll": math.radians(x[2]), "C": np.array(x[3:6]), "fpx": math.exp(x[6])}


def solve_persp(model, img, size, ortho, d0=30.0, iters=200, fixed_angles=False, prior=None):
    """Levenberg-Marquardt on (az, el, roll, camera position, log focal)
    from the orthographic fit.  With fixed_angles, az and el keep the
    orthographic values (roll, position and focal are still solved).

    A few anchors on nearly one plane do not fix distance and focal length
    apart, so `prior` may hold weak priors from what the photo shows:
      cam_z  = (value, sigma)  height of the camera over the deck (m)
      dist   = (value, sigma)  distance to the mount centre (m)
      roll   = (value, sigma)  image roll (deg; verticals in the photo)
      el_p   = (value, sigma)  view elevation (deg; deck / top seen or not)
    each adds (x - value) / sigma * 2 px to the residuals."""
    W, H = size
    r, u, fw = _axes(ortho["az"], ortho["el"], ortho["roll"])
    k = ortho["k"]
    # 3D point that the ortho fit puts at the image centre, camera d0 behind it
    R = np.array([[math.cos(ortho["roll"]), -math.sin(ortho["roll"])],
                  [math.sin(ortho["roll"]), math.cos(ortho["roll"])]])
    v = (np.array([W / 2, H / 2]) - ortho["t"]) * np.array([1, -1]) / k
    vp = R.T @ v
    rr, uu, ff = basis(ortho["az"], ortho["el"])
    centre_plane = rr * vp[0] + uu * vp[1]
    # depth of the model's centre along the view
    zc = model.mean(0) @ ff
    centre = centre_plane + ff * zc
    cam = {"az": ortho["az"], "el": ortho["el"], "roll": ortho["roll"], "C": centre - ff * d0, "fpx": k * d0}
    x = _pack(cam)
    free = np.ones(7, bool)
    if fixed_angles:
        free[:2] = False

    prior = prior or {}
    mc = model.mean(0)

    def resid(x):
        c = _unpack(x)
        p, _ = persp_project(model, c, size)
        out = [(p - img).ravel()]
        if "cam_z" in prior:
            v, sg = prior["cam_z"]
            out.append([(c["C"][2] - v) / sg * 2.0])
        if "dist" in prior:
            v, sg = prior["dist"]
            out.append([(np.linalg.norm(c["C"] - mc) - v) / sg * 2.0])
        if "el_p" in prior:
            v, sg = prior["el_p"]
            out.append([(c["el"] - v) / sg * 2.0])
        if "roll" in prior:
            v, sg = prior["roll"]
            out.append([(math.degrees(c["roll"]) - v) / sg * 2.0])
        return np.concatenate([np.ravel(o) for o in out])

    lam = 1e-3
    r0 = resid(x)
    for _ in range(iters):
        J = np.zeros((len(r0), 7))
        for j in np.nonzero(free)[0]:
            h = 1e-4 if j in (0, 1, 2, 6) else 1e-3
            e = np.zeros(7)
            e[j] = h
            J[:, j] = (resid(x + e) - resid(x - e)) / (2 * h)
        A = J.T @ J
        g = J.T @ r0
        while True:
            step = -np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), g)
            r1 = resid(x + step)
            if (r1 ** 2).sum() < (r0 ** 2).sum():
                x, r0 = x + step, r1
                lam = max(lam / 3, 1e-7)
                break
            lam *= 4
            if lam > 1e8:
                break
        if lam > 1e8 or np.abs(step).max() < 1e-7:
            break
    cam = _unpack(x)
    cam["C"] = np.asarray(cam["C"])
    p, z = persp_project(model, cam, size)
    cam["pred"] = p
    cam["depth"] = z
    cam["rms_px"] = float(np.sqrt(((p - img) ** 2).sum(1).mean()))
    return cam


def render_persp(cam, size, path):
    W, H = size
    r, u, fw = _axes(cam["az"], cam["el"], cam["roll"])
    c = bpy.data.cameras.new("FitCam")
    c.type = "PERSP"
    c.sensor_fit = "HORIZONTAL"
    c.sensor_width = 36.0
    c.lens = cam["fpx"] * 36.0 / W
    c.clip_start = 0.1
    c.clip_end = 400
    ob = bpy.data.objects.new("FitCam", c)
    bpy.context.scene.collection.objects.link(ob)
    from mathutils import Matrix
    r_bl = Vector(P(*r)) - Vector(P(0, 0, 0))
    u_bl = Vector(P(*u)) - Vector(P(0, 0, 0))
    M = Matrix((r_bl, u_bl, r_bl.cross(u_bl))).transposed()
    ob.matrix_world = Matrix.Translation(P(*cam["C"])) @ M.to_4x4()
    sc = bpy.context.scene
    sc.camera = ob
    scene.setup_render(16, W, H, transparent=True)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ob)
    return path


# ---------------------------------------------------------------------------
# rendering with the fitted camera
# ---------------------------------------------------------------------------

def set_elevation(parts, elev):
    """Turn the gun parts about the trunnion axis (Blender X = gun-frame s;
    the muzzle is at Blender -Y, so raising it is a negative turn)."""
    from mathutils import Matrix
    piv = P(S.TRUNNION_F, 0.0, S.TRUNNION_Z)
    M = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(-elev), 4, "X") @ Matrix.Translation(-piv)
    for k in ("Barrel", "Collar", "MuzzleBrake", "MuzzleFace", "Cradle"):
        o = parts[k]
        o.matrix_world = M @ o.matrix_world


def render_fitted(fit, size, path):
    """Ortho camera for which gun-frame X maps to image px = k R proj(X) + t."""
    W, H = size
    az, el, k, th = fit["az"], fit["el"], fit["k"], fit["roll"]
    right, up, fwd = basis(az, el)
    # image centre -> view-plane coordinates
    t = fit["t"]
    c_img = np.array([W / 2, H / 2])
    v = (c_img - t) * np.array([1, -1]) / k
    R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
    vp = R.T @ v
    centre = right * vp[0] + up * vp[1]
    loc = centre - fwd * 60.0
    cam = bpy.data.cameras.new("FitCam")
    cam.type = "ORTHO"
    cam.ortho_scale = max(W, H) / k
    cam.clip_end = 200
    ob = bpy.data.objects.new("FitCam", cam)
    bpy.context.scene.collection.objects.link(ob)
    # camera axes in Blender: -Z = view, +X = image right, +Y = image up
    r_bl = Vector((right[1], -right[0], right[2]))
    u_bl = Vector((up[1], -up[0], up[2]))
    # roll: image (x, y-up) = k R(th) (p_right, p_up), so the image axes in
    # the view plane are R(th)^T applied to right / up
    r2 = r_bl * math.cos(th) - u_bl * math.sin(th)
    u2 = r_bl * math.sin(th) + u_bl * math.cos(th)
    f_bl = r2.cross(u2)
    from mathutils import Matrix
    M = Matrix((r2, u2, f_bl)).transposed()
    ob.matrix_world = Matrix.Translation(P(*loc)) @ M.to_4x4()
    sc = bpy.context.scene
    sc.camera = ob
    scene.setup_render(16, W, H, transparent=True)
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(ob)
    return path


def overlay(ref_path, render_path, marks, out_prefix):
    from PIL import Image, ImageDraw, ImageFilter
    ref = Image.open(ref_path).convert("RGB")
    ren = Image.open(render_path).convert("RGBA")
    a = ren.split()[3]
    edge = a.point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.FIND_EDGES)
    edge = edge.filter(ImageFilter.MaxFilter(3))
    ov = Image.blend(ref, Image.alpha_composite(ref.convert("RGBA"), ren).convert("RGB"), 0.35)
    red = Image.new("RGB", ref.size, (255, 30, 30))
    ov.paste(red, (0, 0), edge)
    d = ImageDraw.Draw(ov)
    for name, (x, y), (px, py) in marks:
        d.ellipse((x - 5, y - 5, x + 5, y + 5), outline=(0, 255, 0), width=2)
        d.line((x, y, px, py), fill=(255, 255, 0), width=2)
        d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(255, 255, 0))
    ov.save(out_prefix + "_overlay.png")
    W, H = ref.size
    sbs = Image.new("RGB", (W * 2, H), "white")
    sbs.paste(ref, (0, 0))
    bg = Image.new("RGBA", ren.size, (200, 205, 210, 255))
    sbs.paste(Image.alpha_composite(bg, ren).convert("RGB"), (W, 0))
    sbs.save(out_prefix + "_side.png")


def main(refdir, outdir, names=None):
    os.makedirs(outdir, exist_ok=True)
    data = json.load(open(REFS))
    parts, cols, mats = build.build()
    scene.setup_world()
    res = {}
    cur_elev = 0.0
    for ref in data["refs"]:
        if names and ref["name"] not in names:
            continue
        path = os.path.join(refdir, ref["file"])
        if not os.path.exists(path):
            print("[compare] missing", path)
            continue
        from PIL import Image
        size = Image.open(path).size
        elev = ref.get("elev", 0.0)
        set_elevation(parts, elev - cur_elev)
        cur_elev = elev
        names_, model, img, use = [], [], [], []
        for nm, xy, *flag in ref["points"]:
            names_.append(nm)
            model.append(feature(nm, ref["side"], elev))
            img.append(xy)
            use.append(not flag or flag[0] != "check")
        model, img, use = np.array(model), np.array(img, float), np.array(use)
        fit = solve(model[use], img[use], ref["az"], ref["el"], ref.get("az_rng", 20), ref.get("el_rng", 20))
        k = fit["k"]
        rp = os.path.join(outdir, ref["name"] + "_render.png")
        if ref.get("camera", "persp") == "persp":
            pri = {k: tuple(ref[k]) for k in ("cam_z", "dist", "roll", "el_p") if isinstance(ref.get(k), list)}
            d0 = pri["dist"][0] if "dist" in pri else 30.0
            cam = solve_persp(model[use], img[use], size, fit, d0=d0,
                              fixed_angles=ref.get("fix_angles", False) or
                              (ref.get("az_rng", 20) == 0 and ref.get("el_rng", 20) == 0),
                              prior=pri)
            pr, depth = persp_project(model, cam, size)
            err = np.linalg.norm(pr - img, axis=1) * depth / cam["fpx"]
            render_persp(cam, size, rp)
            C = cam["C"]
            info = {"type": "perspective", "azimuth": round(cam["az"], 2), "elevation": round(cam["el"], 2),
                    "roll_deg": round(math.degrees(cam["roll"]), 2),
                    "position_m": [round(float(c), 2) for c in C],
                    "distance_m": round(float(np.linalg.norm(C - model.mean(0))), 1),
                    "focal_px": round(cam["fpx"], 1),
                    "focal_35mm": round(cam["fpx"] * 36.0 / max(size), 1)}
        else:
            # predictions for all points (anchors and checks)
            R = np.array([[math.cos(fit["roll"]), -math.sin(fit["roll"])],
                          [math.sin(fit["roll"]), math.cos(fit["roll"])]])
            pr = (k * (R @ project(model, fit["az"], fit["el"]).T)).T * np.array([1, -1]) + fit["t"]
            err = np.linalg.norm(pr - img, axis=1) / k
            render_fitted(fit, size, rp)
            info = {"type": "orthographic", "azimuth": round(fit["az"], 2), "elevation": round(fit["el"], 2),
                    "roll_deg": round(math.degrees(fit["roll"]), 2), "px_per_m": round(k, 2)}
        marks = [(n, tuple(i), tuple(p)) for n, i, p in zip(names_, img, pr)]
        overlay(path, rp, marks, os.path.join(outdir, ref["name"]))
        res[ref["name"]] = {
            "camera": info,
            "rms_m": round(float(np.sqrt((err[use] ** 2).mean())), 3),
            "points_m": {n: [round(float(e), 3), "anchor" if u else "check"] for n, e, u in zip(names_, err, use)},
        }
        print("[compare]", ref["name"], json.dumps(res[ref["name"]], ensure_ascii=False))
    json.dump(res, open(os.path.join(outdir, "residuals.json"), "w"), indent=1, ensure_ascii=False)
    return res


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    main(args[0], args[1], args[2:] or None)
