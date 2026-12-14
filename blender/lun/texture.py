"""Paint the Lun texture atlases with numpy.

Each textured object is rasterised into its atlas in UV space while the
3-D position and normal are interpolated over every triangle ("position
map").  Paint, panel lines, rivets and markings are then functions of the
vehicle coordinates (s, y, z), so markings land exactly where the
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
# finishes of the Lun
#   derbent  : the blue-grey repaint of the Patriot park at Derbent (2026):
#              fresh paint over the old riveted skin, panel joints and rivet
#              rows showing through, a little dust on the upper surfaces
#   kaspiysk : the vehicle as it stood at Kaspiysk and on the beach at Derbent
#              (2010s - 2024): faded light grey with the paint peeling to the
#              green primer and bare metal, rust streaks, the bottom and the
#              undersides of the wing and flaps black-brown
# ---------------------------------------------------------------------------

def lin_c(name):
    return srgb(S.PAINT[name]) ** 2.2


SCHEMES = {
    "derbent": dict(base="derbent", dark="derbent_dark", weather=0.30, peel=0.0, rust=0.06, under=0.10),
    "kaspiysk": dict(base="faded", dark="faded_dark", weather=1.0, peel=0.55, rust=0.75, under=0.85),
}
SOOT = np.array([0.03, 0.028, 0.026], np.float32)
DUST = np.array([0.40, 0.37, 0.32], np.float32)
RUST = lin_c("rust")
PRIMER = lin_c("primer")
BARE = np.array([0.42, 0.43, 0.44], np.float32)
UNDER = np.array([0.045, 0.038, 0.032], np.float32)


def mix(a, b, t):
    t = t[..., None] if np.ndim(t) == 2 else t
    return a * (1 - t) + b * t


class Painter:
    """Accumulates base colour, roughness, metal and height for one atlas."""

    def __init__(self, pos, nrm, mask, seed=1, scheme="derbent"):
        self.pos, self.nrm, self.mask = pos, nrm, mask
        H, W = mask.shape
        self.sc = SCHEMES[scheme]
        self.scheme = scheme
        self.col = lin_c(self.sc["base"])
        self.col_dark = lin_c(self.sc["dark"])
        self.s, self.y, self.z = pos[..., 0], pos[..., 1], pos[..., 2]
        self.base = np.tile(self.col, (H, W, 1)).astype(np.float32)
        self.rough = np.full((H, W), 0.50, np.float32)
        self.metal = np.full((H, W), 0.18, np.float32)
        self.h = np.zeros((H, W), np.float32)
        self.ao = np.ones((H, W), np.float32)
        self.weather = self.sc["weather"]
        self.seed = seed
        self.n1 = fbm((H, W), seed, 260.0)
        self.n2 = fbm((H, W), seed + 10, 30.0)
        self.protect = np.zeros((H, W), bool)       # texels left alone by the weathering

    def fill(self, col, where):
        self.base = mix(self.base, col, np.asarray(where, np.float32))

    def seam(self, m, depth=0.0008, dark=0.16):
        self.h -= m * depth
        self.base *= (1 - dark * (0.5 + self.weather) * m)[..., None]
        self.ao *= 1 - 0.20 * m

    def raised(self, m, height=0.0008, light=0.0):
        self.h += m * height
        self.base *= (1 + light * m)[..., None]

    def rivets(self, along, across, rows, pitch=0.11, r=0.010):
        """Rivet heads in rows at across = rows, every `pitch` along."""
        m = line_at(across, rows, r) * np.clip(1.0 - np.abs(((along + 0.5 * pitch) % pitch) - 0.5 * pitch) / r, 0, 1)
        self.h += m * 0.0012
        self.ao *= 1 - 0.06 * m

    def streaks(self, where, amount, col=RUST):
        """Run-off streaks: noise stretched along the image rows (round the
        lofted sections = down the sides)."""
        H, W = self.mask.shape
        rng = np.random.default_rng(self.seed + 77)
        g = rng.random((max(2, H // 400), max(2, W // 6))).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)
        st = np.asarray(im, np.float32) / 255.0
        st = np.clip((st - 0.62) / 0.25, 0, 1) * where
        self.base = mix(self.base, col, st * amount * (0.4 + 0.6 * self.n2))
        self.rough = np.clip(self.rough + 0.15 * st * amount, 0, 1)

    def finish(self):
        w = self.weather
        sc = self.sc
        up = np.clip(self.nrm[..., 2], 0, 1)
        down = np.clip(-self.nrm[..., 2], 0, 1)
        free = ~self.protect
        var = (self.n1 - 0.5) * 0.07 + (self.n2 - 0.5) * 0.035
        self.base *= (1 + var * (0.4 + w))[..., None]
        # sun-faded upper surfaces, dust on top
        self.base = mix(self.base, self.base * 1.06 + 0.01, up * 0.4 * w * free)
        self.base = mix(self.base, DUST, up * 0.10 * w * (0.3 + 0.9 * self.n1) * free)
        # peeling paint: primer and bare metal where the noise is high
        if sc["peel"] > 0:
            n3 = fbm(self.mask.shape, self.seed + 31, 90.0)
            peel = np.clip((n3 - (0.70 - 0.20 * sc["peel"])) / 0.05, 0, 1) * free
            bare = peel * np.clip((self.n2 - 0.55) / 0.08, 0, 1)
            self.base = mix(self.base, PRIMER, peel * 0.85)
            self.base = mix(self.base, BARE, bare * 0.7)
            self.metal = np.where(bare > 0.5, 0.75, self.metal)
            self.rough = np.clip(self.rough + 0.12 * peel, 0, 1)
            self.h += 0.0004 * (1 - peel)
            rust = np.clip((n3 - 0.80) / 0.06, 0, 1) * (0.4 + 0.6 * down) * free
            self.base = mix(self.base, RUST, rust * sc["rust"])
        # undersides darker (salt, oil, the beach)
        self.base = mix(self.base, UNDER, down ** 1.5 * sc["under"] * (0.6 + 0.4 * self.n1) * free)
        self.rough = np.clip(self.rough + (self.n2 - 0.5) * 0.10 + up * 0.06 * w, 0.2, 0.95)
        self.base[~self.mask] = self.col


def hull_chine(s):
    import hull as H
    ss = np.asarray(s, np.float64)
    grid = np.linspace(0.0, S.S_HULL_END, 700)
    zc = np.array([H.params(float(x))["zc"] for x in grid])
    return np.interp(ss, grid, zc).astype(np.float32)


# ---------------------------------------------------------------------------

def paint_hull(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    b = np.abs(y)
    zc = hull_chine(s)
    side = np.abs(n[..., 1]) > 0.55
    roof = (~side) & (n[..., 2] > 0.3) & (z > 5.0)
    bottom = (z < zc + 0.04) & (n[..., 2] < 0.3)
    # skin panels: transverse joints every third frame, longitudinal strakes
    trans = line_mask(s, 3 * S.FRAME_PITCH, 0.006, offset=0.25) * (s > 2.9)
    longi_side = line_at(z, [S.DECK_EDGE_Z - 0.55, 4.85, 3.75, 2.65, 1.55], 0.006) * side
    longi_roof = line_at(b, [0.80, 1.65], 0.006) * roof
    longi_bot = line_at(b, [0.85, 1.65], 0.006) * bottom
    p.seam(np.maximum.reduce([trans, longi_side, longi_roof, longi_bot]))
    # rivet rows along the joints and the frames between them
    p.rivets(s, z, [S.DECK_EDGE_Z - 0.55 + d for d in (-0.03, 0.03)] + [4.82, 4.88, 3.72, 3.78], 0.10)
    fr = line_mask(s, S.FRAME_PITCH, 0.010, offset=0.25) * (s > 2.9) * (side | roof)
    p.h += fr * np.clip(1.0 - np.abs(((z + 0.05) % 0.10) - 0.05) / 0.010, 0, 1) * 0.0010 * side
    p.h += fr * np.clip(1.0 - np.abs(((b + 0.05) % 0.10) - 0.05) / 0.010, 0, 1) * 0.0010 * roof
    # the raised crease along the deck edge and the nose cap joint
    p.raised(np.exp(-((z - S.DECK_EDGE_Z) / 0.02) ** 2) * side, 0.003)
    p.seam(line_at(s, [2.86, S.COCKPIT["s0"], S.COCKPIT["s1"]], 0.008) * (z > 4.0), 0.0015, 0.25)
    # keel bar, chine strip and the step
    p.raised(line_at(b, [0.0], 0.05) * bottom * (s > 1.0), 0.004)
    p.seam(np.exp(-((z - zc) / 0.012) ** 2) * (s > 3.0), 0.0012, 0.25)
    p.seam(line_at(s, [S.S_STEP], 0.015) * (z < 2.0), 0.002, 0.4)
    # walkway on the deck between the launchers: non-slip, darker
    walk = roof & (b < 1.9) & (s > 11.0) & (s < 50.0)
    p.fill(p.col_dark, walk * 0.35)
    p.rough = np.where(walk, p.rough + 0.18, p.rough)
    # the cockpit: anti-glare panel ahead of the windscreen
    glare = (s > 3.6) & (s < 4.9) & (b < 1.2) & (z > 6.1)
    p.fill(lin_c("black") * 1.6, glare * 0.85)
    p.protect |= glare
    # boot-top: the hull below the chine a touch darker, waterline
    wl = np.exp(-((z - 1.25) / 0.05) ** 2) * (s > 6.0) * side
    p.seam(wl * 0.4, 0.0, 0.10)
    p.fill(p.col_dark, bottom * 0.25)
    # run-off streaks down the sides below the portholes and the deck edge
    p.streaks(side & (z < S.DECK_EDGE_Z), 0.35 * p.sc["rust"] + 0.05)
    # soot behind the engine block on the deck
    soot = (roof & (s > 16.5) & (s < 24.0)).astype(np.float32)
    p.base = mix(p.base, SOOT, soot * np.exp(-(s - 16.5) / 3.0) * 0.25 * (0.4 + 0.6 * p.n1))


def wing_x(s, b):
    import wing as Wg
    le = Wg.le(b)
    te = S.WING_TE(np.clip(b, 0, S.WING_TIP_B))
    return (s - le) / np.maximum(te - le, 1e-3), te


def paint_wing(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    b = np.abs(y)
    lower = n[..., 2] < -0.05
    x, te = wing_x(s, b)
    hinge = S.FLAP_HINGE(np.clip(b, S.WING_ROOT_B, S.WING_TIP_B))
    flap = s > hinge - 0.02
    # leading-edge strip, spars, ribs, the fixed vane line, flap hinge
    p.seam(line_at(s, [S.WING_LE_S + 0.95], 0.008) * (b > S.WING_ROOT_B))
    p.seam(line_at(x, [0.32, 0.62], 0.0012) * ~flap)
    p.seam(line_at(s - S.SLOT_LINE(np.clip(b, S.WING_ROOT_B, S.WING_TIP_B)), [0.0], 0.008) * ~flap)
    p.seam(line_mask(b, 1.50, 0.007, offset=0.35) * ~flap * 0.7)
    p.seam(line_at(b, S.FLAP_B, 0.012) * flap)
    p.rivets(b, x, [0.315, 0.325, 0.615, 0.625], 0.12, 0.012)
    p.rivets(s, b, list(np.arange(0.35, 21.0, 1.5) - 0.03) + list(np.arange(0.35, 21.0, 1.5) + 0.03), 0.12, 0.012)
    # walkway on the inner wing (non-slip panels)
    walk = (~lower) & (b > 2.6) & (b < 7.5) & (x > 0.12) & (x < 0.55)
    p.fill(p.col_dark, walk * 0.30)
    p.rough = np.where(walk, p.rough + 0.15, p.rough)
    # leading-edge erosion; under the flaps soot from the engines blown back
    wear = np.clip((p.n2 - 0.70) / 0.05, 0, 1) * (x < 0.03) * p.weather
    p.base = mix(p.base, BARE, wear * 0.5)
    p.base = mix(p.base, SOOT, lower * (b < 12.0) * 0.10 * (0.5 + p.weather))
    p.streaks(lower | flap, 0.4 * p.sc["rust"], SOOT)


def paint_tail(p):
    s, y, z, n = p.s, p.y, p.z, p.nrm
    import tail as A_
    T = S.TAILPLANE
    fin = (np.abs(n[..., 1]) > 0.5) & ((np.abs(z - T["z"]) > 0.7) | (np.abs(y) < 0.9))
    tp = ~fin
    zz = np.clip(z, S.RUDDER["z0"], S.RUDDER["z1"])
    grid = np.linspace(S.RUDDER["z0"], S.RUDDER["z1"], 64)
    h_s = np.interp(zz, grid, [A_.rudder_hinge(float(g)) for g in grid])
    rud = fin & (s > h_s - 0.02) & (z > S.RUDDER["z0"] - 0.05)
    bb = np.clip(np.abs(y), 0, T["half_span"])
    gb = np.linspace(0, T["half_span"], 64)
    tp_h = np.interp(bb, gb, [A_.tp_hinge(float(g)) for g in gb])
    elev = tp & (s > tp_h - 0.02)
    p.seam(line_mask(z, 1.10, 0.007, offset=0.3) * fin * ~rud * 0.7)
    p.seam(line_mask(np.abs(y), 1.20, 0.007, offset=0.3) * tp * ~elev * 0.7)
    p.seam(line_at(z, [S.RUDDER["z_split"]], 0.012) * rud)
    p.seam(line_at(np.abs(y), S.ELEVATOR_B, 0.012) * elev)
    p.rivets(s, z, list(np.arange(7.5, 18.0, 1.10) + 0.3), 0.11, 0.012)
    # radar-transparent panels of the fin leading edge between the pods
    le = np.array([A_.fin_le(float(v)) for v in np.linspace(7.0, 18.0, 64)])
    fin_le = np.interp(z, np.linspace(7.0, 18.0, 64), le)
    die = fin & (s < fin_le + 0.9) & (z > 9.0)
    p.fill(p.col * 0.92, die * 0.6)
    p.streaks(fin, 0.30 * p.sc["rust"])


def paint_misc(p, oid, names):
    s, y, z, n = p.s, p.y, p.z, p.nrm

    def sel(*prefixes):
        return np.isin(oid, [i for i, nm in enumerate(names) if nm.startswith(prefixes)])
    nac = sel("Nacelle_")
    pyl = sel("EnginePylon_")
    lau = sel("Launcher_")
    pod = sel("Pod_")
    endp = sel("Endplate_")
    cab = sel("GunStand_", "GunnerCabin_", "TailCabin", "RoofHatch")
    under = n[..., 2] < -0.25
    # nacelles: cowl joints, hinge lines, soot round the nozzles
    p.seam(line_at(s, [9.62, 10.9, 13.3, 15.6], 0.008) * nac)
    noz = nac & (s > S.ENG_S_NOZ - 1.0)
    p.base = mix(p.base, SOOT, noz * np.clip((s - (S.ENG_S_NOZ - 1.0)) / 1.0, 0, 1) ** 1.5 * 0.65)
    p.protect |= noz
    # the red-brown inlet lips of the 2026 repaint stay grey; the ducts are a
    # separate material
    p.seam(line_at(s, [11.5, 14.0], 0.008) * pyl)
    p.seam(line_at(np.abs(y), [2.3, 4.3, 6.45, 8.6, 10.2], 0.008) * pyl * 0.7)
    p.base = mix(p.base, SOOT, pyl * np.clip((s - 16.2) / 0.8, 0, 1) * 0.5)
    # launchers: panel joints between the bands, stencilled arrows on the covers
    p.seam(line_mask(s, 1.30, 0.007, offset=0.4) * lau * 0.8)
    # radar pods: radome panel joints (meridians and rings)
    p.seam(line_mask(s, 0.85, 0.008) * pod * 0.6)
    # end-plate floats: frames, the keel and the chine
    p.seam(line_mask(s, 1.10, 0.007, offset=0.2) * endp * 0.7)
    p.base = mix(p.base, UNDER, endp * under * 0.25 * (0.4 + p.sc["under"]))
    # gun stands and cabins: frame lines
    p.seam(line_mask(s, 0.55, 0.006) * cab * 0.5)
    p.streaks(nac | pyl | lau | endp, 0.3 * p.sc["rust"])
