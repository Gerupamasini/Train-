"""Checks of the E7 / W7 model.

  python3 blender/e7/verify.py                      exported GLB files and the
                                                    shape against the photo points
  python3 blender/e7/verify.py <refs dir> <out dir> also draw the model lines over
                                                    the reference photographs

photos.json holds the camera solution of four photographs and the points
measured on them.  The photographs are not in the repository (copyright, see
models/e7/REFERENCES.md).
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
ROOT = os.path.dirname(os.path.dirname(HERE))

import spec as S            # noqa: E402
import surf                 # noqa: E402
from body import coupler_seam, headlight_loop, Shell  # noqa: E402

PH = json.load(open(os.path.join(HERE, "photos.json"), encoding="utf-8"))
OFF_SKIN = ("ydc", "wp", "pil")          # bogie cover, wipers, pillar inside the glass


def project(ph, X):
    c = PH["photos"][ph]
    q = (np.asarray(X, float) - c["pos"]) @ np.array(c["rot"]).T
    w, h = c["size"]
    return np.stack([w / 2 + c["f"] * q[:, 0] / q[:, 2], h / 2 + c["f"] * q[:, 1] / q[:, 2]], 1)


# ---------------------------------------------------------------------------

def read_glb(path):
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + n])
    return j, b[28 + n:]


def accessor(j, data, i):
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    dt = {5126: "<f4", 5125: "<u4", 5123: "<u2", 5121: "u1"}[a["componentType"]]
    k = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    o = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    r = np.frombuffer(data, dt, a["count"] * k, o)
    return r.reshape(-1, k) if k > 1 else r


def check_glb(path):
    j, data = read_glb(path)
    bad, tris, flipped, total = [], 0, 0, 0
    size = {}
    for m in j["meshes"]:
        lo, hi = np.full(3, 9e9), np.full(3, -9e9)
        for q in m["primitives"]:
            P, N = accessor(j, data, q["attributes"]["POSITION"]), accessor(j, data, q["attributes"]["NORMAL"])
            I = accessor(j, data, q["indices"]).astype(int).reshape(-1, 3)
            if not (np.isfinite(P).all() and np.isfinite(N).all()):
                bad.append(m["name"] + ": not finite")
            if np.abs(np.linalg.norm(N, axis=1) - 1).max() > 0.02:
                bad.append(m["name"] + ": normal length")
            g = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]).astype(float)
            a = np.linalg.norm(g, axis=1)
            ok = a > 1e-7
            flipped += int((np.einsum("ij,ij->i", g[ok] / a[ok, None], N[I[ok]].mean(1)) < -0.2).sum())
            total += int(ok.sum())
            tris += len(I)
            lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
        size[m["name"]] = (lo, hi)
    print(f"{os.path.basename(path)}: {os.path.getsize(path) / 1e6:.2f} MB, {len(j['meshes'])} meshes, {len(j['materials'])} materials, "
          f"{len(j.get('images', []))} images, {tris} triangles stored once, {flipped} of {total} against their normals", bad or "")
    return size, bad, flipped / total


def shape():
    """Published sizes and the distance of the photo points from the skin."""
    sk = surf.Skin()
    G = sk.G.reshape(-1, 3)
    rows = [("nose to coupling plane", 26000, (G[:, 0].max() - S.X_HOOD) * 1000),
            ("width", 3380, 2000 * G[:, 1].max()), ("roof height", 3650, 1000 * G[:, 2].max()),
            ("bogie centres", 17500, 2000 * S.BOGIE_X), ("wheelbase", 2500, 1000 * S.WHEELBASE), ("gauge", 1435, 1000 * S.GAUGE),
            ("floor height", 1300, 1000 * S.ZF)]
    for n, a, b in rows:
        print(f"  {n:32s} published {a:6d}  model {b:8.1f}  {b - a:+.1f} mm")
    # finer sampling of the surface around the closest vertex
    from scipy.optimize import minimize
    out = []
    for n, q in PH["points"].items():
        if n.startswith(OFF_SKIN):
            continue
        X = np.array(q["xyz"])
        d = np.linalg.norm(sk.G - X, axis=2)
        i, k = np.unravel_index(d.argmin(), d.shape)
        f = lambda v: float(np.linalg.norm(sk.pos(np.clip(v[:1], 0, surf.P_END), np.clip(v[1:], 0, 2))[0] - X))
        r = minimize(f, [sk.p[i], sk.t[k]], method="Nelder-Mead", options=dict(xatol=1e-5, fatol=1e-6, initial_simplex=None))
        out.append((min(r.fun, d.min()) * 1000, n))
    v = np.array([o[0] for o in out])
    print(f"  {len(v)} photo points on the skin: mean {v.mean():.1f} mm, 90 % within {np.percentile(v, 90):.1f} mm, worst",
          ", ".join(f"{n} {d:.0f}" for d, n in sorted(out)[::-1][:4]))


def reprojection():
    for ph, c in PH["photos"].items():
        e = []
        for q in PH["points"].values():
            for key, uv in q["px"].items():
                if key[0] == ph:
                    X = np.array(q["xyz"]) * [1, c["side"] * (-1 if len(key) > 1 else 1), 1]
                    e.append(project(ph, X[None])[0] - uv)
        print(f"  photo {ph}: {len(e)} points, reprojection rms {np.sqrt(np.mean(np.square(e))):.2f} px")


def overlay(refs, out):
    from PIL import Image, ImageDraw
    sh = Shell()
    sk = sh.sk
    x = np.linspace(4.5, 13.15, 500)
    p = np.linspace(0, surf.P_END, 900)
    bi, bo = surf.table(S.BAND_IN), surf.table(S.BAND_OUT_Z)
    cs = coupler_seam(sh)
    h = headlight_loop()
    lines = [("blue", sk.top(x, bi(x))), ("red", sk.side(x[x < 12.88], bo(x[x < 12.88]))), ("lime", sk.pos(p, np.ones(900))),
             ("white", sk.pos(p, np.full(900, 2.0))), ("magenta", sk.pos(cs[:, 0], cs[:, 1])),
             ("cyan", sk.side(np.r_[h[:, 0], h[0, 0]], np.r_[h[:, 1], h[0, 1]]))]
    os.makedirs(out, exist_ok=True)
    for ph, c in PH["photos"].items():
        im = Image.open(os.path.join(refs, c["file"])).convert("RGB")
        k = 3
        im = im.resize((im.width * k, im.height * k), 3)
        d = ImageDraw.Draw(im)
        for col, P in lines:
            for s in (1, -1):
                if s != c["side"] and ph == "A":
                    continue
                d.line([tuple(a) for a in project(ph, P * [1, s, 1]) * k], fill=col, width=2)
        im.save(os.path.join(out, f"overlay_{ph}.jpg"), quality=88)
        print("  wrote", os.path.join(out, f"overlay_{ph}.jpg"))


if __name__ == "__main__":
    fail = 0
    for v in S.VARIANTS:
        for lod in ("", "_lod1"):
            _size, bad, share = check_glb(os.path.join(ROOT, "models", "e7", "game", f"e7_{v}{lod}.glb"))
            fail += bool(bad) or share > 0.01
    print("sizes (mm)")
    shape()
    print("camera solution")
    reprojection()
    if len(sys.argv) > 2:
        overlay(sys.argv[1], sys.argv[2])
    sys.exit(1 if fail else 0)
