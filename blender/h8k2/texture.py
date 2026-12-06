"""Paint the H8K2 texture atlases with numpy.

Each textured object is rasterised into its atlas in UV space while the
3-D position and normal are interpolated over every triangle ("position
map").  Paint, panel lines, rivets and markings are then functions of the
aircraft coordinates (s, y, z), so markings land exactly where the
references put them, whatever the UV layout.

Outputs per atlas: <name>_basecolor.png (sRGB), <name>_orm.png
(R = ambient occlusion, G = roughness, B = metallic) and <name>_normal.png
(OpenGL / glTF convention).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import spec as S
from geom import S0

# ---------------------------------------------------------------------------
# rasteriser
# ---------------------------------------------------------------------------


def mesh_arrays(ob):
    """World positions, normals and UVs per triangle corner."""
    import bpy
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    M = np.array(ob.matrix_world)
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co = (np.c_[co, np.ones(nv)] @ M.T)[:, :3]
    nt = len(me.loop_triangles)
    tl = np.empty(nt * 3, int)
    me.loop_triangles.foreach_get("loops", tl)
    tv = np.empty(nt * 3, int)
    me.loop_triangles.foreach_get("vertices", tv)
    uvl = me.uv_layers.active
    uv = np.empty(len(me.loops) * 2)
    uvl.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    ln = np.empty(len(me.loops) * 3)
    try:
        me.corner_normals.foreach_get("vector", ln)
    except AttributeError:
        me.loops.foreach_get("normal", ln)
    ln = ln.reshape(-1, 3) @ np.array(M)[:3, :3].T
    P = co[tv].reshape(-1, 3, 3)
    N = ln[tl].reshape(-1, 3, 3)
    U = uv[tl].reshape(-1, 3, 2)
    ev.to_mesh_clear()
    return P, N, U


def rasterize(objs, W, H):
    """Returns pos (H,W,3) in aircraft coords (s,y,z), nrm (H,W,3) in
    aircraft axes, mask (H,W) bool, oid (H,W) int (index into objs)."""
    pos = np.zeros((H, W, 3), np.float32)
    nrm = np.zeros((H, W, 3), np.float32)
    mask = np.zeros((H, W), bool)
    oid = np.full((H, W), -1, np.int16)
    for k, ob in enumerate(objs):
        P, N, U = mesh_arrays(ob)
        # Blender (X, Y, Z) -> aircraft (s, y, z)
        P = np.stack([P[..., 1] + S0, P[..., 0], P[..., 2]], -1)
        N = np.stack([N[..., 1], N[..., 0], N[..., 2]], -1)
        px = U[..., 0] * W - 0.5
        py = (1.0 - U[..., 1]) * H - 0.5
        # skip triangles whose UVs are degenerate or inconsistent with their
        # 3-D size (faces created by boolean cutters carry no real UVs)
        a3 = 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=-1)
        a2 = 0.5 * np.abs((px[:, 1] - px[:, 0]) * (py[:, 2] - py[:, 0]) - (px[:, 2] - px[:, 0]) * (py[:, 1] - py[:, 0]))
        zero = (np.abs(U).sum(-1) < 1e-7).any(-1)
        dens = a2 / np.maximum(a3, 1e-12)
        ok = ~zero & (a2 > 1e-9)
        med = np.median(dens[ok]) if ok.any() else 0.0
        ok &= dens < 6.0 * med
        for t in np.nonzero(ok)[0]:
            x0, y0 = px[t], py[t]
            xmin, xmax = int(math.floor(x0.min())), int(math.ceil(x0.max()))
            ymin, ymax = int(math.floor(y0.min())), int(math.ceil(y0.max()))
            xmin, ymin = max(xmin, 0), max(ymin, 0)
            xmax, ymax = min(xmax, W - 1), min(ymax, H - 1)
            if xmax < xmin or ymax < ymin:
                continue
            (ax, bx, cx), (ay, by, cy) = x0, y0
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            gx, gy = np.meshgrid(np.arange(xmin, xmax + 1), np.arange(ymin, ymax + 1))
            l0 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            l1 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            l2 = 1 - l0 - l1
            e = -1e-3
            inside = (l0 >= e) & (l1 >= e) & (l2 >= e)
            if not inside.any():
                continue
            yy, xx = gy[inside], gx[inside]
            L = np.stack([l0[inside], l1[inside], l2[inside]], -1)
            pos[yy, xx] = L @ P[t]
            nn = L @ N[t]
            nrm[yy, xx] = nn / np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-9)
            mask[yy, xx] = True
            oid[yy, xx] = k
    return pos, nrm, mask, oid


def dilate(arrs, mask, n=8):
    """Grow valid texels into empty ones (UV island padding)."""
    m = mask.copy()
    for _ in range(n):
        grow = np.zeros_like(m)
        acc = [np.zeros_like(a, dtype=np.float32) for a in arrs]
        cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sm = np.roll(np.roll(m, dy, 0), dx, 1)
            for a, ac in zip(arrs, acc):
                sa = np.roll(np.roll(a, dy, 0), dx, 1)
                if a.ndim == 3:
                    ac += sa * sm[..., None]
                else:
                    ac += sa * sm
            cnt += sm
        new = (~m) & (cnt > 0)
        for a, ac in zip(arrs, acc):
            if a.ndim == 3:
                a[new] = ac[new] / cnt[new][:, None]
            else:
                a[new] = ac[new] / cnt[new]
        m |= new
    return m


# ---------------------------------------------------------------------------
# small procedural helpers
# ---------------------------------------------------------------------------

def hash_noise(shape, seed, scale_px):
    """Smooth value noise by upsampling random grids."""
    rng = np.random.default_rng(seed)
    H, W = shape
    h = max(2, int(H / scale_px))
    w = max(2, int(W / scale_px))
    g = rng.random((h, w)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
    return np.asarray(im, np.float32) / 255.0


def fbm(shape, seed, base_px, octaves=4):
    out = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        out += amp * hash_noise(shape, seed + o, base_px / (2 ** o))
        tot += amp
        amp *= 0.5
    return out / tot


def line_mask(x, pitch, width, offset=0.0):
    """Soft lines at x = offset + k*pitch (world units)."""
    d = np.abs(((x - offset + 0.5 * pitch) % pitch) - 0.5 * pitch)
    return np.clip(1.0 - d / width, 0.0, 1.0)


def line_at(x, values, width):
    out = np.zeros_like(x)
    for v in values:
        out = np.maximum(out, np.clip(1.0 - np.abs(x - v) / width, 0.0, 1.0))
    return out


def dots(a, b, pitch_a, pitch_b, r, off_a=0.0, off_b=0.0):
    """Rivet heads on a grid in (a, b) world coordinates."""
    da = ((a - off_a + 0.5 * pitch_a) % pitch_a) - 0.5 * pitch_a
    db = ((b - off_b + 0.5 * pitch_b) % pitch_b) - 0.5 * pitch_b
    d = np.sqrt(da * da + db * db)
    return np.clip(1.0 - d / r, 0.0, 1.0)


def srgb(c):
    return np.array(c, np.float32) / 255.0


def disc(pos2, centre, r, soft=0.004):
    d = np.sqrt((pos2[0] - centre[0]) ** 2 + (pos2[1] - centre[1]) ** 2)
    return np.clip((r - d) / soft + 0.5, 0.0, 1.0)


def text_stamp(text, height_px=400, font_size=None):
    """Rasterise text into a float mask (white on black)."""
    font = None
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf"):
        if os.path.exists(f):
            font = ImageFont.truetype(f, font_size or height_px)
            break
    if font is None:
        font = ImageFont.load_default()
    bb = font.getbbox(text)
    w, h = bb[2] - bb[0] + 20, bb[3] - bb[1] + 20
    im = Image.new("L", (w, h), 0)
    ImageDraw.Draw(im).text((10 - bb[0], 10 - bb[1]), text, fill=255, font=font)
    return np.asarray(im, np.float32) / 255.0


def stamp(img_mask, a, b, a0, a1, b0, b1):
    """Sample a text mask over the world rectangle a0..a1 (left->right),
    b0..b1 (bottom->top)."""
    h, w = img_mask.shape
    u = (a - a0) / (a1 - a0)
    v = 1.0 - (b - b0) / (b1 - b0)
    inside = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    out = np.zeros_like(a, dtype=np.float32)
    iu = np.clip((u * w).astype(int), 0, w - 1)
    iv = np.clip((v * h).astype(int), 0, h - 1)
    out[inside] = img_mask[iv[inside], iu[inside]]
    return out


# ---------------------------------------------------------------------------
# height -> tangent space normal
# ---------------------------------------------------------------------------

def height_to_normal(h, pos, mask, strength=1.0):
    """h in metres (positive = raised). Tangent frame from the position map."""
    dpu = np.gradient(pos, axis=1)          # world step per texel along U
    dpv = -np.gradient(pos, axis=0)         # along V (image rows go down)
    lu = np.maximum(np.linalg.norm(dpu, axis=-1), 1e-6)
    lv = np.maximum(np.linalg.norm(dpv, axis=-1), 1e-6)
    dhu = np.gradient(h, axis=1) / lu
    dhv = -np.gradient(h, axis=0) / lv
    nx = -dhu * strength
    ny = -dhv * strength
    nz = np.ones_like(h)
    L = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = np.stack([nx / L, ny / L, nz / L], -1)
    n[~mask] = (0, 0, 1)
    return n


def save_set(name, outdir, base, rough, metal, ao, normal):
    os.makedirs(outdir, exist_ok=True)
    b = np.clip(base, 0, 1) ** (1 / 2.2)
    Image.fromarray((b * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(outdir, f"{name}_basecolor.png"), optimize=True)
    orm = np.stack([ao, rough, metal], -1)
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(outdir, f"{name}_orm.png"), optimize=True)
    nm = normal * 0.5 + 0.5
    Image.fromarray((np.clip(nm, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(outdir, f"{name}_normal.png"), optimize=True)


# ---------------------------------------------------------------------------
# paint schemes
# ---------------------------------------------------------------------------

GREEN = srgb(S.PAINT["green"]) ** 2.2
GREY_B = srgb(S.PAINT["grey_bottom"]) ** 2.2
GREY_U = srgb(S.PAINT["grey_under"]) ** 2.2
YELLOW = srgb(S.PAINT["yellow"]) ** 2.2
RED = srgb(S.PAINT["red"]) ** 2.2
WHITE = srgb(S.PAINT["white"]) ** 2.2
ALU = np.array([0.62, 0.63, 0.64], np.float32)


def mix(a, b, t):
    t = t[..., None] if np.ndim(t) == 2 else t
    return a * (1 - t) + b * t


class Painter:
    """Accumulates base colour, roughness, metal and height for one atlas."""

    def __init__(self, pos, nrm, mask, seed=1, weather=0.6):
        self.pos, self.nrm, self.mask = pos, nrm, mask
        H, W = mask.shape
        self.s, self.y, self.z = pos[..., 0], pos[..., 1], pos[..., 2]
        self.base = np.tile(GREEN, (H, W, 1)).astype(np.float32)
        self.rough = np.full((H, W), 0.55, np.float32)
        self.metal = np.zeros((H, W), np.float32)
        self.h = np.zeros((H, W), np.float32)
        self.ao = np.ones((H, W), np.float32)
        self.weather = weather
        self.n1 = fbm((H, W), seed, 160.0)
        self.n2 = fbm((H, W), seed + 10, 24.0)

    def fill(self, col, where):
        self.base = mix(self.base, col, where.astype(np.float32))

    def seam(self, m, depth=0.0010, dark=0.35):
        self.h -= m * depth
        self.base *= (1 - dark * self.weather * m)[..., None]
        self.ao *= 1 - 0.25 * m

    def rivets(self, m, height=0.0006):
        self.h += m * height
        self.base *= (1 - 0.08 * m)[..., None]

    def finish(self):
        w = self.weather
        # tonal variation of the paint, chalky fade on surfaces facing the sky
        up = np.clip(self.nrm[..., 2], 0, 1)
        var = (self.n1 - 0.5) * 0.10 + (self.n2 - 0.5) * 0.05
        self.base *= (1 + var * w)[..., None]
        fade = up * 0.10 * w * (0.6 + 0.8 * self.n1)
        self.base = mix(self.base, np.array([0.30, 0.32, 0.30], np.float32), fade)
        self.rough = np.clip(self.rough + (self.n2 - 0.5) * 0.12 + up * 0.06 * w, 0.15, 0.95)
        self.base[~self.mask] = GREEN


# ---------------------------------------------------------------------------

def paint_hull(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    import hull as H
    chine = np.zeros_like(s)
    # demarcation: hull bottom light grey below the chine line (+ 2 cm)
    zc = np.where(s <= S.S_STEP1, S.CHINE_FWD(np.clip(s, 0.12, S.S_STEP1)),
                  np.where(s <= S.S_STEP2, S.CHINE_AFT(np.clip(s, S.S_STEP1, S.S_STEP2)),
                           S.CHINE_TAIL(np.clip(s, S.S_STEP2, S.S_HULL_END))))
    # the raked chin under the bow cap is green: the grey bottom starts at the
    # forefoot (Kanoya head-on photo: a green band under the bomb-aimer's window)
    zc = np.where(s < S.S_FOREFOOT, np.minimum(zc, S.CHINE_FWD(S.S_FOREFOOT)), zc)
    bottom = (z < zc + 0.03).astype(np.float32)
    p.fill(GREY_B, bottom)
    p.rough = np.where(bottom > 0.5, 0.62, p.rough)
    # panel seams: transverse joints at the frames, longitudinal at seam heights
    side = np.abs(n[..., 1]) > 0.55
    trans = line_mask(s, S.FRAME_PITCH, 0.004, offset=0.33)
    trans_minor = line_mask(s, S.FRAME_PITCH, 0.003, offset=0.33 + S.FRAME_PITCH / 2) * 0.6
    longi_side = line_at(z, S.SIDE_SEAMS_Z, 0.004) * side
    longi_roof = line_at(np.abs(y), [0.32, 0.78], 0.004) * (~side) * (z > 3.0)
    longi_bot = line_at(np.abs(y), [0.40, 0.95], 0.004) * (~side) * (z < 3.0)
    seams = np.maximum.reduce([trans, trans_minor, longi_side, longi_roof, longi_bot])
    p.seam(seams)
    # rivet rows alongside the seams
    rv = dots(s, z, S.FRAME_PITCH, 0.045, 0.0035, off_a=0.33 + 0.018) * side
    rv = np.maximum(rv, dots(s, z, S.FRAME_PITCH / 2, 0.045, 0.0028, off_a=0.33 - 0.018) * side)
    for zz in S.SIDE_SEAMS_Z:
        rv = np.maximum(rv, dots(s, z, 0.045, 10.0, 0.0030, off_b=zz + 0.016) * side)
    p.rivets(rv)
    # keel and chine plating (bottom): heavier strakes
    p.seam(line_at(np.abs(y), [0.06], 0.006) * (z < 2.0), 0.0012, 0.2)
    # hinomaru on the aft hull sides (white border)
    Hm = S.HINOMARU_HULL
    p.fill(WHITE, disc((s, z), (Hm["s"], Hm["z"]), Hm["r_white"]) * side)
    p.fill(RED, disc((s, z), (Hm["s"], Hm["z"]), Hm["r_red"]) * side)
    # small red marks: starboard dot (k06) and the red patch behind the flight deck (k02)
    R_ = S.RED_DOT_STBD
    p.fill(RED, disc((s, z), (R_["s"], R_["z"]), R_["r"]) * side * (y < 0))
    p.fill(RED, ((np.abs(s - 7.45) < 0.16) & (np.abs(z - 4.55) < 0.07) & side).astype(np.float32))
    # draught marks: white ticks with frame numbers just above the chine
    D = S.DRAFT_MARKS
    marks = np.zeros_like(s)
    for k in range(1, D["n"] + 1):
        sk = D["first"] + D["pitch"] * (k - 1)
        sel = side & (np.abs(s - sk) < 0.30)
        if not sel.any():
            continue
        zz = float(np.where(sk <= S.S_STEP1, S.CHINE_FWD(sk), np.where(sk <= S.S_STEP2, S.CHINE_AFT(sk), S.CHINE_TAIL(sk)))) + 0.06
        tick = sel & (np.abs(s - sk) < 0.012) & (z > zz) & (z < zz + 0.17)
        marks = np.maximum(marks, tick.astype(np.float32))
        lab = D.get("labels", ())
        txt = text_stamp(lab[k - 1] if k <= len(lab) else str(k - len(lab)), 120)
        hh = 0.09
        ww = hh * txt.shape[1] / txt.shape[0]
        a_ = np.where(y > 0, s, 2 * sk - s)
        marks = np.maximum(marks, stamp(txt, a_, z, sk - ww / 2, sk + ww / 2, zz + 0.20, zz + 0.20 + hh) * sel)
    p.fill(WHITE, marks)
    # exhaust / oil staining on the upper hull behind the wing root
    stain = np.clip(1 - np.abs(np.abs(y) - 0.9) / 0.6, 0, 1) * np.clip((s - 12.0) / 2.0, 0, 1) * \
        np.clip((17.0 - s) / 3.0, 0, 1) * (z > 4.3) * p.n2
    p.base *= (1 - 0.25 * p.weather * stain)[..., None]
    # water line staining on the bottom
    wl = np.exp(-((z - (zc + 0.03)) / 0.06) ** 2) * (s > 2.0) * (s < 21.0)
    p.base = mix(p.base, np.array([0.12, 0.13, 0.10], np.float32), 0.22 * p.weather * wl * p.n1)


def paint_wing(p, span_axis="y"):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    b = np.abs(y)
    lower = n[..., 2] < -0.05
    p.fill(GREY_U, lower.astype(np.float32))
    import wing as W
    le = S.WING_LE(b)
    te = S.WING_TE(b)
    c = te - le
    x = (s - le) / np.maximum(c, 1e-3)
    # yellow IFF leading edge, inboard part of the wing
    yel = (x < np.where(lower, 0.07, 0.10)) & (b > S.IFF_SPAN[0]) & (b < S.IFF_SPAN[1])
    p.fill(YELLOW, yel.astype(np.float32))
    # hinomaru upper and lower, near the tips (no border)
    Hw = S.HINOMARU_WING
    sc = S.WING_LE(Hw["b"]) + Hw["chord_frac"] * (S.WING_TE(Hw["b"]) - S.WING_LE(Hw["b"]))
    p.fill(RED, disc((s, b), (sc, Hw["b"]), Hw["r"]))
    # ribs (chordwise) and spanwise seams
    ribs = line_mask(b, 0.58, 0.004, offset=0.2)
    spars = line_at(x, [0.12, 0.30, 0.58, 0.74], 0.0012)
    p.seam(np.maximum(ribs * (x < 0.74), spars))
    p.rivets(dots(b, x, 0.58, 0.012, 0.0032, off_a=0.2 + 0.016) * (x < 0.74))
    # fabric control surfaces aft of the hinge: raised rib tapes
    aft = (x > 0.76)
    p.rivets(line_mask(b, 0.22, 0.010) * aft, 0.0010)
    p.rough = np.where(aft, p.rough + 0.08, p.rough)
    # walkway outline on the inner upper wing (behind the inner engine)
    walk = ((b > 1.45) & (b < 2.85) & (x > 0.2) & (x < 0.72) & ~lower)
    edge = walk & ~((b > 1.48) & (b < 2.82) & (x > 0.205) & (x < 0.715))
    p.fill(np.array([0.05, 0.05, 0.05], np.float32), edge.astype(np.float32) * 0.6)
    # exhaust stains over the upper wing behind each engine
    for e in S.ENGINES:
        st = np.exp(-((b - e["b"]) / 0.55) ** 2) * np.clip((s - (e["s_tip"] + 2.4)) / 1.5, 0, 1) * \
            np.clip((S.WING_TE(e["b"]) + 0.5 - s) / 3.0, 0, 1) * (~lower)
        p.base = mix(p.base, np.array([0.04, 0.035, 0.03], np.float32), 0.45 * p.weather * st * (0.5 + 0.5 * p.n2))
    # leading-edge paint wear
    wear = np.clip((p.n2 - 0.70) / 0.05, 0, 1) * (x < 0.010) * (b > 2.0) * p.weather
    p.base = mix(p.base, ALU, wear * 0.55)
    p.metal = np.maximum(p.metal, wear * 0.7)


def paint_tail(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    lower = n[..., 2] < -0.3
    tp = (np.abs(z - S.TAILPLANE["z"]) < 0.4) & (np.abs(y) > 0.35)
    p.fill(GREY_U, (lower & tp).astype(np.float32))
    p.fill(GREY_B, (lower & ~tp & (z < 4.4)).astype(np.float32))
    fin_side = np.abs(n[..., 1]) > 0.6
    # tail code "T-31" (yellow on the Kanoya aircraft), two light bands and the crest
    C = S.FIN_CODE
    code = text_stamp(C["text"], 300)
    hgt = C["height"]
    w = hgt * code.shape[1] / code.shape[0]
    sc, zc = C["s"], C["z"]
    a = np.where(y > 0, s, 2 * sc - s)
    on_fin = fin_side & (z > 5.0)
    m = stamp(code, a, z, sc - w / 2, sc + w / 2, zc - hgt / 2, zc + hgt / 2) * on_fin
    p.fill(YELLOW, m)
    p.fill(WHITE, line_at(z, S.FIN_BANDS_Z, 0.025) * on_fin * 0.85)
    crest = disc((s, z), (25.30, 8.30), 0.17) * (z > 8.30) * on_fin
    p.fill(YELLOW, crest)
    # ribs on the fin and tailplane
    p.seam(line_mask(z, 0.45, 0.004) * fin_side * (z > 5.0))
    p.seam(line_mask(np.abs(y), 0.45, 0.004) * tp * (np.abs(y) > 0.6))
    p.rivets(line_mask(z, 0.18, 0.010) * fin_side * (s > S.FIN["s_hinge"] + 0.02) * (z > 5.0), 0.0010)


COWL_GREY = srgb((0x86, 0x8a, 0x84)) ** 2.2
STRUT_GREY = srgb((0xb2, 0xb3, 0xad)) ** 2.2


def paint_misc(p, oid, names):
    s, y, z, n = p.s, p.y, p.z, p.nrm

    def sel(*prefixes):
        return np.isin(oid, [i for i, nm in enumerate(names) if nm.startswith(prefixes)])
    is_float = sel("Float_")
    is_strut = sel("FloatStrut_")
    is_cowl = sel("Cowl_", "CowlFlaps_", "CarbIntake_", "OilScoop_", "Nacelle_")
    # floats: green deck, light grey bottom
    p.fill(GREY_B, (is_float & (n[..., 2] < -0.25)).astype(np.float32))
    # engine cowlings and nacelles on T-31: dark green above the thrust line,
    # weathered metallic grey below it (Kanoya photos)
    grey = is_cowl * np.clip(0.5 - n[..., 2] / 0.12, 0, 1)
    p.fill(COWL_GREY, grey.astype(np.float32))
    p.metal = np.where(is_cowl, 0.15 + 0.30 * grey, p.metal)
    p.rough = np.where(is_cowl, 0.50 - 0.08 * grey, p.rough)
    p.fill(STRUT_GREY, is_strut.astype(np.float32))
    p.metal = np.where(is_strut, 0.55, p.metal)
    # cowling joints (ring, panel joint, flaps) and nacelle frames
    for e in S.ENGINES:
        lip = e["s_tip"] + 0.66
        near = is_cowl * (np.abs(np.abs(y) - e["b"]) < 1.2)
        for x in (0.30, 0.64, S.COWL_LEN, S.COWL_LEN + S.COWL_FLAP_LEN):
            p.seam(np.exp(-((s - lip - x) / 0.004) ** 2) * near)
        p.seam(line_mask(s - lip, 0.45, 0.003) * near * (s > lip + S.COWL_LEN + S.COWL_FLAP_LEN + 0.2))
        p.rivets(dots(s - lip, z, 0.45, 0.05, 0.004, off_a=0.02) * near * (s > lip + 1.6))
    p.seam(line_mask(s, 0.55, 0.003, 0.1) * is_float)
    # exhaust soot streaking aft from the outlets on both sides of the cowl
    for e in S.ENGINES:
        lip = e["s_tip"] + 0.66
        side = np.exp(-((np.abs(np.abs(y) - e["b"]) - 0.62) / 0.22) ** 2)
        band = np.exp(-((z - e["z"] + 0.15) / 0.45) ** 2)
        st = side * band * np.clip((s - lip - 1.05) / 0.25, 0, 1) * np.exp(-np.clip(s - lip - 1.3, 0, None) / 1.6)
        p.base = mix(p.base, np.array([0.04, 0.035, 0.03], np.float32), 0.4 * p.weather * st * is_cowl)
