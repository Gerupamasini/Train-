"""Accuracy checks of the Mk 45 model against the install drawings (STEP 4).

  python3 blender/mk45/verify.py <variant> <refs dir> <out dir>

1. Orthographic silhouettes of the model (side, plan, front) are rasterised
   at the drawing's own scale and laid over the drawing (red outline), so
   outline, proportion and part positions can be compared by eye.
2. The outline points read off the drawing (spec tables and REF_POINTS
   below) are measured against the model silhouette: signed distance in mm
   (+ = model outside the drawing, - = model inside).
3. Bounding dimensions of the model next to the stated dimensions.

The reference images are not in the repository (copyright, see
models/mk45/REFERENCES.md); the overlays are written to <out dir>.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import spec as S  # noqa: E402

# drawing views: image, (pixel x of u = 0, pixel y of v = 0, mm per px), axes
DRAWINGS = {
    "mod4": {
        "image": "nw_WNUS_5-62_mk45_mounting_sketch_pic.jpg",
        "side": (477.4, 842.0, 13.9, "XZ"),
        "plan": (474.0, 272.5, 13.9, "XY"),
        "front": (1404.0, 414.3, 13.9, "YZ"),
    },
    "mod2": {
        "image": "nw_WNUS_5-54_mk45_sketch.jpg",
        "side": (190.0, 430.1, 18.17, "XZ"),
        "plan": (190.0, 105.8, 18.17, "XY"),
        "front": (740.85, 4.0 + 3161.44 / 17.9, 17.9, "YZ"),
    },
}
CROPS = {
    "mod4": {"side": (180, 580, 1060, 880), "plan": (280, 120, 1060, 420), "front": (1260, 160, 1560, 440)},
    "mod2": {"side": (30, 240, 580, 450), "plan": (30, 0, 580, 200), "front": (630, 0, 850, 200)},
}


def ref_points(variant):
    """Outline points read off the drawing: view -> [(u, v, label)] in mm."""
    if variant == "mod4":
        p = S.M4_PTS
        side = [(p["b_rear"][0], p["b_rear"][2], "rear bottom"), (p["k_rear"][0], p["k_rear"][2], "rear kink"),
                (p["t_rear"][0], p["t_rear"][2], "roof rear"), (p["t_mid"][0], p["t_mid"][2], "roof break"),
                (662.0, 3100.0, "roof front"), (1252.0, 1612.0, "front bend (side view)"),
                (p["b_front"][0], p["b_front"][2], "front bottom"), (S.M4["muzzle"], S.ELEV_Z, "muzzle"),
                (-1000.0, S.M4["height"], "roof top (3225.8)")]
        plan = [(S.M4["rear"], 0.0, "rear face"), (-2372.0, 616.0, "rear corner"), (-1952.0, 1362.0, "rear chamfer bend"),
                (-1724.0, 1536.0, "side rear"), (0.0, S.M4["width"] / 2, "side (width 3124.2)"),
                (834.0, 1536.0, "side front"), (1647.0, 758.0, "front corner"), (S.M4["front"], 500.0, "front face")]
        front = [(1550.0, 445.0, "bottom"), (970.0, 3070.0, "side top"), (580.0, S.M4["height"], "roof edge"),
                 (0.0, S.M4["height"], "roof")]
        return {"side": side, "plan": plan, "front": front}
    # front-edge points within the boot band (Z 2159 +-230) are left out: the
    # side silhouette there is the boot, not the shield
    side = [(x, z, "rear") for x, z in S.M2_REAR[1:-1]] + [(x, z, "front") for x, z in S.M2_FRONT[2:-1]
                                                          if abs(z - S.ELEV_Z) > 230.0]
    side += [(-1000.0, S.M2["height"], "roof top (3161.44)"), (S.M2["muzzle"], S.ELEV_Z, "muzzle")]
    plan = [(-2320.0, 0.0, "rear face"), (-2320.0, 790.0, "rear face end"), (-2241.0, 1014.0, "rear corner"), (-1514.0, 1317.0, ""),
            (-909.0, 1437.0, ""), (-303.0, 1528.0, ""), (303.0, 1546.0, "widest"), (909.0, 1377.0, ""),
            (1212.0, 1136.0, ""), (1454.0, 710.0, ""), (1514.0, 347.0, "")]
    front = [(w, z, "") for z, w in S.M2_HALF[1:-1]]
    return {"side": side, "plan": plan, "front": front}


# ---------------------------------------------------------------------------
# model geometry
# ---------------------------------------------------------------------------

def model_triangles(variant, elev=0.0):
    import bpy
    import build as B
    parts, cols, mats, piv = B.build(variant)
    B.pose(piv, 0.0, elev)
    dg = bpy.context.evaluated_depsgraph_get()
    tris = []
    for o in parts.values():
        if o.type != "MESH":
            continue
        me = o.evaluated_get(dg).to_mesh()
        me.calc_loop_triangles()
        mw = np.array(o.matrix_world)
        co = np.array([v.co for v in me.vertices])
        co = (np.c_[co, np.ones(len(co))] @ mw.T)[:, :3]
        idx = np.array([t.vertices for t in me.loop_triangles])
        tris.append(co[idx] * 1000.0)       # mm
        o.evaluated_get(dg).to_mesh_clear()
    return np.concatenate(tris), parts


def project(tris, axes):
    a = "XYZ".index(axes[0])
    b = "XYZ".index(axes[1])
    return np.stack([tris[..., a], tris[..., b]], axis=-1)


def raster(tri2, ox, oy, scale, size):
    """Silhouette mask of projected triangles (mm) on a pixel grid."""
    im = Image.new("L", size, 0)
    d = ImageDraw.Draw(im)
    for t in tri2:
        d.polygon([(ox + u / scale, oy - v / scale) for u, v in t], fill=255)
    return np.array(im) > 0


def boundary(mask):
    m = mask
    e = np.zeros_like(m)
    e[1:-1, 1:-1] = m[1:-1, 1:-1] & ~(m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:])
    return e


def signed_dist(mask, ox, oy, scale, pts):
    """Signed distance (mm) of each point to the silhouette boundary."""
    ys, xs = np.nonzero(boundary(mask))
    bu = (xs - ox) * scale
    bv = (oy - ys) * scale
    out = []
    for u, v, lab in pts:
        d = np.hypot(bu - u, bv - v).min()
        px, py = int(round(ox + u / scale)), int(round(oy - v / scale))
        inside = 0 <= py < mask.shape[0] and 0 <= px < mask.shape[1] and mask[py, px]
        out.append((u, v, lab, float(d if inside else -d)))
    return out


# ---------------------------------------------------------------------------

def overlay_drawing(variant, tris, refs, outdir):
    cfg = DRAWINGS[variant]
    img = Image.open(os.path.join(refs, cfg["image"])).convert("RGB")
    res = {}
    for view in ("side", "plan", "front"):
        ox, oy, sc, axes = cfg[view]
        t2 = project(tris, axes)
        # pixel-scale mask on the drawing
        mask = raster(t2, ox, oy, sc, img.size)
        ov = img.copy()
        red = Image.new("RGB", img.size, (255, 0, 0))
        fill = Image.fromarray((mask * 60).astype(np.uint8))
        ov = Image.composite(red, ov, fill)
        edge = Image.fromarray((boundary(mask) * 255).astype(np.uint8))
        ov = Image.composite(Image.new("RGB", img.size, (230, 0, 0)), ov, edge)
        x0, y0, x1, y1 = CROPS[variant][view]
        ov = ov.crop((x0, y0, x1, y1))
        ov = ov.resize((ov.width * 2, ov.height * 2), Image.LANCZOS)
        ov.save(os.path.join(outdir, f"overlay_{variant}_{view}.png"))
        # fine mask (5 mm/px) for the point distances
        fs = 5.0
        uu, vv = t2[..., 0], t2[..., 1]
        pad = 400.0
        fox, foy = (-uu.min() + pad) / fs, (vv.max() + pad) / fs
        size = (int((uu.max() - uu.min() + 2 * pad) / fs), int((vv.max() - vv.min() + 2 * pad) / fs))
        fmask = raster(t2, fox, foy, fs, size)
        res[view] = signed_dist(fmask, fox, foy, fs, refs_pts(variant)[view])
    return res


_REF = {}


def refs_pts(variant):
    if variant not in _REF:
        _REF[variant] = ref_points(variant)
    return _REF[variant]


def plot_points(variant, tris, outdir):
    """Model outline with the drawing's outline points (no drawing pixels)."""
    for view, axes in (("side", "XZ"), ("plan", "XY"), ("front", "YZ")):
        t2 = project(tris, axes)
        sc = 8.0
        uu, vv = t2[..., 0], t2[..., 1]
        pad = 600.0
        ox, oy = (-uu.min() + pad) / sc, (vv.max() + pad) / sc
        size = (int((uu.max() - uu.min() + 2 * pad) / sc), int((vv.max() - vv.min() + 2 * pad) / sc))
        mask = raster(t2, ox, oy, sc, size)
        im = Image.new("RGB", size, (255, 255, 255))
        im = Image.composite(Image.new("RGB", size, (205, 210, 218)), im, Image.fromarray((mask * 255).astype(np.uint8)))
        im = Image.composite(Image.new("RGB", size, (40, 60, 120)), im,
                             Image.fromarray((boundary(mask) * 255).astype(np.uint8)))
        d = ImageDraw.Draw(im)
        for u, v, lab in refs_pts(variant)[view]:
            for su in ((1, -1) if view == "front" else (1,)):
                x, y = ox + su * u / sc, oy - v / sc
                d.ellipse((x - 4, y - 4, x + 4, y + 4), outline=(220, 0, 0), width=2)
        im.save(os.path.join(outdir, f"points_{variant}_{view}.png"))


def dims(tris, parts):
    import bpy  # noqa: F401
    sh = parts["Shield"]
    co = np.array([sh.matrix_world @ v.co for v in sh.data.vertices]) * 1000.0
    return {"shield_x": [float(co[:, 0].min()), float(co[:, 0].max())],
            "shield_y": [float(co[:, 1].min()), float(co[:, 1].max())],
            "shield_z": [float(co[:, 2].min()), float(co[:, 2].max())],
            "overall_x": [float(tris[..., 0].min()), float(tris[..., 0].max())]}


def main(variant, refs, outdir):
    os.makedirs(outdir, exist_ok=True)
    tris, parts = model_triangles(variant)
    res = overlay_drawing(variant, tris, refs, outdir) if refs else {}
    plot_points(variant, tris, outdir)
    out = {"variant": variant, "dims_mm": dims(tris, parts), "points": res}
    with open(os.path.join(outdir, f"verify_{variant}.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("[verify]", variant, json.dumps(out["dims_mm"]))
    for view, rows in res.items():
        ds = [abs(r[3]) for r in rows]
        print(f"  {view:5s} n={len(rows):2d} mean |d| {np.mean(ds):6.1f} mm  max {np.max(ds):6.1f} mm")
        for u, v, lab, dd in rows:
            print(f"      ({u:8.1f}, {v:7.1f}) {dd:+7.1f}  {lab}")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if a else "mod4", a[1] if len(a) > 1 else None, a[2] if len(a) > 2 else "/tmp/mk45_verify")
