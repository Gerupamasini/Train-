"""Paint the H-4 texture atlases with numpy.

Each textured object is rasterised into its atlas in UV space while the
3-D position and normal are interpolated over every triangle ("position
map").  Paint, panel lines, rivets and markings are then functions of the
aircraft coordinates (s, y, z), so markings land exactly where the
references put them, whatever the UV layout.

Outputs per atlas: <name>_basecolor.png (sRGB), <name>_orm.jpg
(R = ambient occlusion, G = roughness, B = metallic) and <name>_normal.png
(OpenGL / glTF convention).
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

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
    # the roughness noise does not compress as PNG: JPEG keeps the asset small
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(outdir, f"{name}_orm.jpg"), quality=92, subsampling=0)
    nm = normal * 0.5 + 0.5
    Image.fromarray((np.clip(nm, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(outdir, f"{name}_normal.png"), optimize=True)


# ---------------------------------------------------------------------------
# finish of the H-4 as displayed at Evergreen: light grey overall over the
# birch Duramold skin (colours read from the museum photographs); smooth wooden
# surfaces with faint plywood panel joints, fabric-covered control surfaces
# with rib tapes, NX37602 in black on both sides of the fin
# ---------------------------------------------------------------------------

GREY = srgb(S.PAINT["grey"]) ** 2.2
GREY_T = srgb(S.PAINT["grey_top"]) ** 2.2
GREY_B = srgb(S.PAINT["grey_bottom"]) ** 2.2
BLACK = srgb(S.PAINT["black"]) ** 2.2
ALU = np.array([0.62, 0.63, 0.64], np.float32)
SOOT = np.array([0.04, 0.035, 0.03], np.float32)
DUST = np.array([0.36, 0.35, 0.33], np.float32)


def mix(a, b, t):
    t = t[..., None] if np.ndim(t) == 2 else t
    return a * (1 - t) + b * t


class Painter:
    """Accumulates base colour, roughness, metal and height for one atlas."""

    def __init__(self, pos, nrm, mask, seed=1, weather=0.5):
        self.pos, self.nrm, self.mask = pos, nrm, mask
        H, W = mask.shape
        self.s, self.y, self.z = pos[..., 0], pos[..., 1], pos[..., 2]
        self.base = np.tile(GREY, (H, W, 1)).astype(np.float32)
        self.rough = np.full((H, W), 0.46, np.float32)
        self.metal = np.full((H, W), 0.12, np.float32)
        self.h = np.zeros((H, W), np.float32)
        self.ao = np.ones((H, W), np.float32)
        self.weather = weather
        self.n1 = fbm((H, W), seed, 220.0)
        self.n2 = fbm((H, W), seed + 10, 28.0)

    def fill(self, col, where):
        self.base = mix(self.base, col, np.asarray(where, np.float32))

    def seam(self, m, depth=0.0008, dark=0.18):
        self.h -= m * depth
        self.base *= (1 - dark * self.weather * m)[..., None]
        self.ao *= 1 - 0.18 * m

    def raised(self, m, height=0.0008, light=0.0):
        self.h += m * height
        self.base *= (1 + light * m)[..., None]

    def finish(self):
        w = self.weather
        up = np.clip(self.nrm[..., 2], 0, 1)
        down = np.clip(-self.nrm[..., 2], 0, 1)
        var = (self.n1 - 0.5) * 0.06 + (self.n2 - 0.5) * 0.03
        self.base *= (1 + var * w)[..., None]
        # upper surfaces a touch darker and dustier, under surfaces cleaner
        self.base = mix(self.base, GREY_T * 0.98, up * 0.35)
        dust = up * 0.12 * w * (0.4 + 0.9 * self.n1)
        self.base = mix(self.base, DUST, dust)
        self.base = mix(self.base, GREY_B, down * 0.25)
        self.rough = np.clip(self.rough + (self.n2 - 0.5) * 0.10 + up * 0.08 * w, 0.18, 0.95)
        self.base[~self.mask] = GREY


def hull_chine(s):
    import hull as H
    ss = np.asarray(s, np.float64)
    grid = np.linspace(0.0, S.S_HULL_END, 700)
    zc = np.array([H.params(float(x))["zc"] for x in grid])
    return np.interp(ss, grid, zc).astype(np.float32)


def wing_le(b):
    return S.WING_LE(np.clip(b, 0, S.WING_TIP_B)).astype(np.float32)


def wing_te(b):
    return S.WING_TE(np.clip(b, 0, S.WING_TIP_B)).astype(np.float32)


def text_on_side(p, text, sc, zc, height, where, col=BLACK):
    """Text on both sides reading nose-left (port) / nose-right (starboard)."""
    m = text_stamp(text, 300)
    w = height * m.shape[1] / m.shape[0]
    a = np.where(p.nrm[..., 1] > 0, p.s, 2 * sc - p.s)
    p.fill(col, stamp(m, a, p.z, sc - w / 2, sc + w / 2, zc - height / 2, zc + height / 2) * where)


# ---------------------------------------------------------------------------

def paint_hull(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    zc = hull_chine(s)
    side = np.abs(n[..., 1]) > 0.55
    roof = (~side) & (z > 4.0)
    bottom = (z < zc + 0.03)
    # plywood panel joints: frames every 8 ft panel, strakes on the sides,
    # roof and bottom; keel strip and chine strip
    trans = line_mask(s, 2.44, 0.004, offset=0.9)
    longi_side = line_at(z, S.SIDE_SEAMS_Z, 0.004) * side
    longi_roof = line_at(np.abs(y), [0.65, 1.9], 0.004) * roof
    longi_bot = line_at(np.abs(y), [0.9, 2.1], 0.004) * bottom
    p.seam(np.maximum.reduce([trans * (s > 2.0), longi_side, longi_roof, longi_bot]))
    # keel bar and the chine spray strip (raised)
    p.raised(line_at(np.abs(y), [0.0], 0.05) * bottom * (s > 0.4), 0.004)
    p.seam(np.exp(-((z - zc) / 0.010) ** 2) * (s > 0.3), 0.0012, 0.30)
    p.raised(np.exp(-((z - zc - 0.03) / 0.018) ** 2) * (s > 0.3), 0.003)
    # the outlined window band (raised doubler) on the port side
    B = S.BAND
    band = (y > 0) & (s > B["s0"]) & (s < B["s1"]) & (z > B["z0"]) & (z < B["z1"]) & side
    p.raised(band.astype(np.float32), 0.0015)
    p.seam(line_mask(s, 0.61, 0.0035, offset=0.0) * band * 0.6)
    # EXPERIMENTAL placard above the bow doors
    E = S.EXPERIMENTAL
    text_on_side(p, E["text"], E["s"], E["z"], E["height"], side)
    # door leaf: hinge line and latch plates
    L = S.DOOR_LEAF
    p.seam(line_at(s, [L["s0"] + 0.05], 0.004) * (z > L["z0"]) * (z < L["z1"]) * side * 0.6)
    # water line, spray and handling marks on the bottom
    wl = np.exp(-((z - (zc + 0.25)) / 0.12) ** 2) * (s > 2.0) * (s < 40.0)
    p.base = mix(p.base, np.array([0.30, 0.31, 0.29], np.float32), 0.20 * p.weather * wl * p.n1)
    grime = bottom * np.clip((p.n1 - 0.45) / 0.3, 0, 1) * 0.18 * p.weather
    p.base = mix(p.base, np.array([0.22, 0.22, 0.20], np.float32), grime)
    p.rough = np.where(bottom, p.rough + 0.06, p.rough)
    # deck walkway scuffs forward of the cab and round the hatch
    walk = roof & (np.abs(y) < 0.6) & (((s > 1.0) & (s < 4.6)) | ((s > 12.0) & (s < 16.0)))
    wear = np.clip((p.n2 - 0.72) / 0.05, 0, 1) * walk * p.weather
    p.base = mix(p.base, np.array([0.45, 0.44, 0.42], np.float32), wear * 0.5)
    # streaks below the round openings and the portholes
    for (sv, zv) in S.ROUND_VENTS:
        st = np.exp(-((s - sv) / 0.12) ** 2) * (z < zv) * np.exp(-(zv - z) / 1.5) * side
        p.base = mix(p.base, SOOT, 0.08 * p.weather * st)


def paint_wing(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    b = np.abs(y)
    lower = n[..., 2] < -0.05
    le, te = wing_le(b), wing_te(b)
    c = np.maximum(te - le, 1e-3)
    x = (s - le) / c
    A, Fl = S.AILERON, S.FLAP
    a_ch = A["chord0"] + (A["chord1"] - A["chord0"]) * np.clip((b - A["b0"]) / (A["b1"] - A["b0"]), 0, 1)
    fabric = (s > te - a_ch - 0.02) & (b > A["b0"] - 0.05) & (b < A["b1"] + 0.05)
    # wooden structure: spar lines, rib bays, access panels at the engines
    ribs = line_mask(b, 1.22, 0.004, offset=0.3) * ~fabric
    spars = line_at(x, [0.08, 0.22, 0.62], 0.0010)
    p.seam(np.maximum.reduce([ribs * 0.6, spars * ~fabric]))
    for e in S.ENGINES:
        acc = (np.abs(b - e["b"]) < 1.3) & (x > 0.05) & (x < 0.30) & ~lower
        edge = np.maximum(line_at(b, [e["b"] - 1.3, e["b"] + 1.3], 0.004), line_at(x, [0.05, 0.30], 0.0006))
        p.seam(edge * acc * 1.0 + edge * 0.0)
        # oil and exhaust stains streaming back from each nacelle
        for sb in (e["b"] - 0.55, e["b"] + 0.55):
            st = np.exp(-((b - sb) / 0.30) ** 2) * np.clip((x - 0.03) / 0.05, 0, 1) * np.exp(-np.clip(x - 0.1, 0, None) / 0.35)
            p.base = mix(p.base, SOOT, 0.18 * p.weather * st * (0.5 + 0.5 * p.n2) * (lower | (x < 0.25)))
    # fabric ailerons: rib tapes and a duller finish
    p.raised(line_mask(b, 0.38, 0.012) * fabric, 0.0010)
    p.rough = np.where(fabric, p.rough + 0.10, p.rough)
    p.metal = np.where(fabric, 0.05, p.metal)
    # control-surface hinge lines
    p.seam(np.exp(-((s - (te - a_ch)) / 0.008) ** 2) * (b > A["b0"]) * (b < A["b1"]))
    f_ch = Fl["chord0"] + (Fl["chord1"] - Fl["chord0"]) * np.clip((b - Fl["b0"]) / (Fl["b1"] - Fl["b0"]), 0, 1)
    p.seam(np.exp(-((s - (te - f_ch)) / 0.008) ** 2) * (b > Fl["b0"]) * (b < Fl["b1"]))
    # leading-edge erosion and walkway scuffs on the inner wing
    wear = np.clip((p.n2 - 0.72) / 0.05, 0, 1) * (x < 0.015) * p.weather
    walk = (b > 3.0) & (b < 27.0) & (x > 0.12) & (x < 0.55) & ~lower
    wear = np.maximum(wear, np.clip((p.n2 - 0.80) / 0.04, 0, 1) * walk * p.weather * 0.5)
    p.base = mix(p.base, np.array([0.46, 0.45, 0.43], np.float32), wear * 0.5)


def paint_tail(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    T = S.TAILPLANE
    fin_side = (np.abs(n[..., 1]) > 0.6) & (z > T["z"] + 0.6) | ((np.abs(n[..., 1]) > 0.6) & (np.abs(y) < 1.3) & (z > 8.5))
    tp = (np.abs(z - T["z"]) < 0.9) & (np.abs(y) > 0.9)
    # registration on both sides of the fin
    C = S.FIN_CODE
    text_on_side(p, C["text"], C["s"], C["z"], C["height"], fin_side & (z > T["z"] + 1.0))
    import airframe as A_
    hinge = np.array([A_.rudder_hinge(float(zz)) for zz in np.linspace(8.0, 25.0, 64)])
    h_s = np.interp(z, np.linspace(8.0, 25.0, 64), hinge)
    rud = fin_side & (s > h_s + 0.03)
    tp_h = S.TP_HINGE(np.clip(np.abs(y), 0, T["half_span"]))
    elev = tp & (s > tp_h + 0.03)
    # fin structure and fabric surfaces with rib tapes
    p.seam(line_mask(z, 1.22, 0.004, offset=0.4) * fin_side * ~rud * 0.6)
    p.seam(line_mask(np.abs(y), 1.22, 0.004, offset=0.4) * tp * ~elev * 0.6)
    p.raised(line_mask(z, 0.36, 0.012) * rud, 0.0010)
    p.raised(line_mask(np.abs(y), 0.36, 0.012) * elev, 0.0010)
    p.rough = np.where(rud | elev, p.rough + 0.10, p.rough)
    p.metal = np.where(rud | elev, 0.05, p.metal)
    p.seam(np.exp(-((s - h_s) / 0.008) ** 2) * fin_side)
    p.seam(np.exp(-((s - tp_h) / 0.008) ** 2) * tp)


def paint_misc(p, oid, names):
    s, y, z, n = p.s, p.y, p.z, p.nrm

    def sel(*prefixes):
        return np.isin(oid, [i for i, nm in enumerate(names) if nm.startswith(prefixes)])
    is_float = sel("Float_")
    is_nac = sel("Nacelle_", "Chin_")
    is_cab = sel("Cab", "ObsHatch")
    under = n[..., 2] < -0.25
    # floats: plank joints, keel and spray strips, water stains on the bottom
    p.seam(line_mask(s, 1.22, 0.003, 0.3) * is_float * 0.6)
    p.base = mix(p.base, np.array([0.25, 0.26, 0.24], np.float32), 0.15 * p.weather * (is_float & under) * p.n1)
    # nacelles: panel joints, exhaust and oil staining aft
    for e in S.ENGINES:
        near = np.abs(np.abs(y) - e["b"]) < 1.5
        le = float(S.WING_LE(e["b"]))
        p.seam(line_at(s, [le - 1.6, le - 0.8, le], 0.004) * is_nac * near)
        side = np.exp(-((np.abs(np.abs(y) - e["b"]) - 0.62) / 0.25) ** 2)
        st = side * np.clip((s - (le - 2.3)) / 0.3, 0, 1) * np.exp(-np.clip(s - (le - 2.0), 0, None) / 2.0)
        p.base = mix(p.base, SOOT, 0.35 * p.weather * st * is_nac * (0.5 + 0.5 * p.n2))
        oil = is_nac & under & near
        p.base = mix(p.base, SOOT, 0.12 * p.weather * oil * p.n1)
    # cab: frame lines round the windscreen and a dark anti-glare band
    p.seam(line_mask(s, 0.61, 0.003, 0.2) * is_cab * 0.4)
