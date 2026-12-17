"""Hull cross-sections of the H8K2 as a scale drawing (DXF, editable in AutoCAD).

  python3 blender/h8k2/sections.py                -> models/h8k2/sections/h8k2_sections_1-30.dxf (+ preview svg)
  python3 blender/h8k2/sections.py --scale 72     -> the same sections at 1/72
  python3 blender/h8k2/sections.py --at 2.0,8.5   -> sections at other stations (s in m, spec.py frame)

Every section is drawn as straight LINE entities, seen from the front
(looking aft; the hull is symmetric), in millimetres at model scale.

* HULL: the hull outline, straight from the analytic sections the hull loft is
  built from (hull.params / hull.half_section), sampled densely and reduced to
  straight segments that stay within TOL_MM of the curve on the drawing.
  At a step the fore and aft sides are separate sections (region fwd/aft/tail).
* STRAKE, REF_PARTS: parts that sit on the hull at the station (spray strakes;
  wing, canopy, tail surfaces) cut from the built model (print variant) with
  the section plane; the reference parts only near the hull.
* CENTER, DATUM: centre line and the datum z = 0 (forebody keel at the main
  step), TEXT: labels.

Needs bpy and ezdxf (pip install bpy ezdxf).
"""
import argparse
import math
import os
import sys

import bpy
import bmesh
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import ezdxf                # noqa: E402
from ezdxf.enums import TextEntityAlignment  # noqa: E402

import build as B           # noqa: E402
import hull as H            # noqa: E402
import spec as S            # noqa: E402
from geom import S0         # noqa: E402

OUT = os.path.join(ROOT, "models", "h8k2", "sections")

# Sections marked on the side view (red lines, numbered from the nose).  The
# stations were read off the side view against the draught marks along the
# chine (0.535 m apart, spec.DRAFT_MARKS); lines 3 and 4 are the main and the
# rear step, where the hull changes abruptly: both sides of each are drawn.
#   (label, station s [m], hull region (None = auto), name)
SECTIONS = [
    ("1", 1.65, None, "機首"),
    ("2", 4.25, None, "風防前端"),
    ("3F", S.S_STEP1, "fwd", "主段・前側"),
    ("3R", S.S_STEP1, "aft", "主段・後側"),
    ("4F", S.S_STEP2, "aft", "後段・前側"),
    ("4R", S.S_STEP2, "tail", "後段・後側"),
    ("5", 26.35, None, "尾部"),
]
S_TIP = S.BOW_TURRET["s_front"]        # front of the bow glazing (the nose tip)

TOL_MM = 0.01            # max. deviation of the line segments from the curve (drawing mm)
PITCH_MM = 160.0         # spacing of the sections on the sheet
REF_MARGIN = (0.6, 1.0)  # reference parts: shown up to this far outside the hull (|y|, above the top) [m]

STRAKE_PARTS = ("Katsuobushi_",)
REF_PARTS = ("Wing_", "Canopy", "TailFairing", "Fin", "Rudder", "Tailplane_", "Elevator_")
ROOT_CAPPED = ("Wing_", "Tailplane_", "Elevator_")   # halves closed by a flat cap on y = 0

FONT = "msgothic.ttc"            # MS ゴシック (AutoCAD on Japanese Windows)
PREVIEW_FONT = "ipag.ttf"        # IPA ゴシック for the preview render here


# ---------------------------------------------------------------------------
# geometry
# ---------------------------------------------------------------------------

def simplify(pts, tol):
    """Douglas-Peucker on an open polyline (n, 2); keeps both ends."""
    pts = np.asarray(pts, float)
    keep = np.zeros(len(pts), bool)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        d = b - a
        L = math.hypot(*d)
        seg = pts[i + 1:j] - a
        if L < 1e-12:
            dist = np.hypot(seg[:, 0], seg[:, 1])
        else:
            dist = np.abs(seg[:, 0] * d[1] - seg[:, 1] * d[0]) / L
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = i + 1 + k
            keep[m] = True
            stack += [(i, m), (m, j)]
    return pts[keep]


def hull_section(s, region, tol):
    """Closed outline [(y, z), ...] (m) of the hull at s; port keel -> top,
    then starboard top -> keel.  Also returns the section parameters."""
    pr = H.params(s, region)
    half = np.array(H.half_section(pr, 400, 800, 800))
    d = np.hypot(*np.diff(half, axis=0).T)
    half = half[np.concatenate([[True], d > 1e-9])]
    half = simplify(half, tol)
    stbd = [(-y, z) for y, z in half[::-1][1:-1]]
    return [tuple(p) for p in half] + stbd, pr


def part_cuts(parts, s, prefixes):
    """Line segments ((y0, z0), (y1, z1)) where the plane at station s cuts the
    named parts of the built model."""
    dg = bpy.context.evaluated_depsgraph_get()
    segs = []
    for name in sorted(parts):
        ob = parts[name]
        if ob.type != "MESH" or not name.startswith(prefixes):
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        ev.to_mesh_clear()
        bm.transform(ob.matrix_world)
        ys = [v.co.y for v in bm.verts]
        Y = s - S0
        if not ys or Y < min(ys) or Y > max(ys):
            bm.free()
            continue
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-7,
                                     plane_co=(0.0, Y, 0.0), plane_no=(0.0, 1.0, 0.0))
        for e in res["geom_cut"]:
            if not isinstance(e, bmesh.types.BMEdge):
                continue
            a, b = e.verts[0].co, e.verts[1].co
            if name.startswith(ROOT_CAPPED) and abs(a.x) < 1e-6 and abs(b.x) < 1e-6:
                continue                      # root cap on the centre line (inside)
            if (a - b).length > 1e-7:
                segs.append(((a.x, a.z), (b.x, b.z)))
        bm.free()
    return segs


def clip(seg, box):
    """Liang-Barsky: part of the segment inside box (y0, z0, y1, z1) or None."""
    (x0, y0), (x1, y1) = seg
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - box[0]), (dx, box[2] - x0), (-dy, y0 - box[1]), (dy, box[3] - y0)):
        if abs(p) < 1e-15:
            if q < 0:
                return None
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return None
    return (x0 + t0 * dx, y0 + t0 * dy), (x0 + t1 * dx, y0 + t1 * dy)


# ---------------------------------------------------------------------------
# drawing
# ---------------------------------------------------------------------------

def new_doc():
    doc = ezdxf.new("R2013", setup=True, units=ezdxf.units.MM)
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LTSCALE"] = 2.0
    for name, color, lt, lw, desc in (
            ("HULL", 7, "CONTINUOUS", 35, "胴体断面の外形"),
            ("STRAKE", 3, "CONTINUOUS", 25, "かつおぶし（波押さえ）"),
            ("REF_PARTS", 4, "DASHED", 18, "参考: 主翼・風防・尾部（胴体付近のみ）"),
            ("CENTER", 1, "CENTER", 18, "機体中心線"),
            ("DATUM", 8, "CONTINUOUS", 18, "基準線 z=0（主段直前の竜骨）"),
            ("TEXT", 7, "CONTINUOUS", 18, "注記")):
        la = doc.layers.add(name, color=color, linetype=lt)
        la.dxf.lineweight = lw
        la.description = desc
    doc.styles.add("JP", font=FONT)
    return doc


def text(msp, s, x, y, h, align=TextEntityAlignment.TOP_CENTER):
    t = msp.add_text(s, height=h, dxfattribs={"layer": "TEXT", "style": "JP"})
    t.set_placement((x, y), align=align)
    return t


def draw(scale, sections, parts):
    k = 1000.0 / scale                 # m (real) -> mm on the drawing
    tol = TOL_MM / k
    doc = new_doc()
    msp = doc.modelspace()
    summary = []
    for i, (lab, s, region, title) in enumerate(sections):
        x0 = i * PITCH_MM
        ring, pr = hull_section(s, region, tol)
        n = len(ring)
        for j in range(n):
            (ya, za), (yb, zb) = ring[j], ring[(j + 1) % n]
            msp.add_line((x0 + ya * k, za * k), (x0 + yb * k, zb * k), dxfattribs={"layer": "HULL"})
        ymax = max(y for y, _ in ring)
        zmin = min(z for _, z in ring)
        zmax = max(z for _, z in ring)
        n_str = n_ref = 0
        for seg in part_cuts(parts, s, STRAKE_PARTS):
            msp.add_line(*[(x0 + y * k, z * k) for y, z in seg], dxfattribs={"layer": "STRAKE"})
            n_str += 1
        box = (-ymax - REF_MARGIN[0], zmin - 0.5, ymax + REF_MARGIN[0], zmax + REF_MARGIN[1])
        top = zmax
        for seg in part_cuts(parts, s, REF_PARTS):
            c = clip(seg, box)
            if c is None or math.dist(*c) < 1e-6:
                continue
            msp.add_line(*[(x0 + y * k, z * k) for y, z in c], dxfattribs={"layer": "REF_PARTS"})
            top = max(top, c[0][1], c[1][1])
            n_ref += 1
        # centre line and datum
        msp.add_line((x0, zmin * k - 8), (x0, top * k + 8), dxfattribs={"layer": "CENTER"})
        w = (ymax + REF_MARGIN[0]) * k + 4
        msp.add_line((x0 - w, 0.0), (x0 + w, 0.0), dxfattribs={"layer": "DATUM"})
        # labels
        d_tip = s - S_TIP
        y_t = min(0.0, zmin * k) - 8
        text(msp, f"断面 {lab}  {title}", x0, y_t, 4.0)
        lines = [
            f"機首先端から {d_tip:.3f} m（s = {s:.3f} m）",
            f"1/{scale:g} 模型で機首先端から {d_tip * k:.1f} mm",
            f"全幅 {2 * ymax:.3f} m → {2 * ymax * k:.1f} mm",
            f"竜骨 z = {zmin:.3f} m → {zmin * k:.1f} mm",
            f"上面 z = {zmax:.3f} m → {zmax * k:.1f} mm",
        ]
        for j, ln in enumerate(lines):
            text(msp, ln, x0, y_t - 7 - 4.6 * j, 2.8)
        summary.append(dict(label=lab, title=title, s=s, region=pr["region"], tip=d_tip,
                            width=2 * ymax, keel=zmin, top=zmax, lines=n, strake=n_str, ref=n_ref))
    # title block
    x_l = -PITCH_MM / 2
    y_top = max(r["top"] for r in summary) * k + 40
    text(msp, "川西 二式飛行艇一二型（H8K2）胴体断面図", x_l, y_top, 6.0, TextEntityAlignment.TOP_LEFT)
    notes = [
        f"縮尺 1/{scale:g}・単位 mm（図の 1 mm = 1/{scale:g} 模型の 1 mm）。各断面は前から見た図（左右対称）。",
        "基準線 DATUM = 主段直前の竜骨の高さ（z = 0）。中心線 CENTER = 機体中心。",
        "画層 HULL = 胴体外形、STRAKE = かつおぶし、REF_PARTS = 主翼・風防・尾部の参考線（胴体付近だけ）。",
        "断面 3F/3R・4F/4R は主段・後段のすぐ前とすぐ後ろ。出典: blender/h8k2（spec.py・hull.py）。",
    ]
    for j, ln in enumerate(notes):
        text(msp, ln, x_l, y_top - 10 - 5 * j, 3.0, TextEntityAlignment.TOP_LEFT)
    return doc, summary


def preview(doc, path_svg):
    """Render the drawing to SVG (ezdxf drawing add-on, black on white) to check it."""
    from ezdxf.addons.drawing import Frontend, RenderContext, layout, svg
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
    doc.styles.get("JP").dxf.font = PREVIEW_FONT
    try:
        backend = svg.SVGBackend()
        ctx = RenderContext(doc)
        ctx.set_current_layout(doc.modelspace())
        cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
        Frontend(ctx, backend, config=cfg).draw_layout(doc.modelspace())
        page = layout.Page(0, 0, layout.Units.mm, margins=layout.Margins.all(8))
        txt = backend.get_string(page, settings=layout.Settings(output_coordinate_space=100000))
    finally:
        doc.styles.get("JP").dxf.font = FONT
    with open(path_svg, "w", encoding="utf-8") as f:
        f.write(txt)
    return path_svg


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scale", type=float, default=30.0, help="model scale 1/N (default 30)")
    ap.add_argument("--at", help="comma separated stations s [m] instead of the marked sections")
    ap.add_argument("--out", help="output .dxf path")
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args()
    secs = SECTIONS
    if a.at:
        secs = [(str(i + 1), float(v), None, "") for i, v in enumerate(a.at.split(","))]
    parts, _cols, _mats = B.build("print")
    doc, summary = draw(a.scale, secs, parts)
    os.makedirs(OUT, exist_ok=True)
    path = a.out or os.path.join(OUT, f"h8k2_sections_1-{a.scale:g}.dxf")
    doc.saveas(path)
    print(f"[h8k2] {path}")
    for r in summary:
        print(f"  {r['label']:>3} s={r['s']:6.3f} ({r['region']:4}) tip+{r['tip']:6.3f} m  "
              f"width {r['width']:.3f}  keel {r['keel']:.3f}  top {r['top']:.3f}  "
              f"lines {r['lines']}  strake {r['strake']}  ref {r['ref']}")
    if not a.no_preview:
        print(f"[h8k2] {preview(doc, path[:-4] + '_preview.svg')}")


if __name__ == "__main__":
    main()
