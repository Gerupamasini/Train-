"""Parametric wheelsets for any gauge and wheel size.

Origin of a wheelset: axle centre, the axle along Y (spin about Y).
Profiles are (radius, lateral position) loops of the +Y wheel, revolved
around the axle; the -Y wheel is its mirror image.

    wheel_profile(gauge=1.435, r=0.43)           Shinkansen 860 mm wheel
    wheel_profile(gauge=1.067, r=0.43)           narrow-gauge 860 mm wheel
    wheelset(coll, M, gauge, r, discs="wheel")  wheels + axle + journals
                                                 (+ brake discs)

The tread is the standard conical profile (1:40), the flange 30 mm high
and 32 mm thick at the gauge line; back-to-back distance gauge - 75 mm
(1,360 mm on standard gauge, 990 mm on 1,067 mm).
"""
import math

from lib import bl


def back_to_back(gauge):
    return gauge - 0.075


def wheel_profile(gauge=1.435, r=0.43, rim_w=0.125, flange_h=0.030, flange_t=0.032, rim_d=0.072,
                  web_t=0.034, hub_r=0.125, hub_w=0.19, web_at=0.45, cone=1 / 40):
    """Closed (radius, y) profile of the +Y wheel: hub, straight web, rim,
    flange (rounded tip) and conical tread.  r: nominal tread radius at
    the taping line (70 mm from the inner rim face)."""
    yi = back_to_back(gauge) / 2           # inner rim face
    yo = yi + rim_w                        # outer rim face
    wc = yi + rim_w * web_at               # web centre plane
    w0, w1 = wc - web_t / 2, wc + web_t / 2
    h0, h1 = wc - hub_w / 2, wc + hub_w / 2
    rr = r - rim_d                         # rim inner radius
    tl = yi + 0.070                        # taping line

    def tread(y):
        return r + (tl - y) * cone

    fh, ft = flange_h, flange_t
    return [
        (0.0, h0), (hub_r, h0), (hub_r + 0.025, w0), (rr - 0.02, w0), (rr, yi + 0.004), (rr + 0.004, yi),
        # flange back, rounded tip, flank down to the tread
        (r + fh - 0.012, yi), (r + fh - 0.004, yi + 0.004), (r + fh, yi + 0.012), (r + fh - 0.003, yi + 0.020),
        (r + fh - 0.012, yi + ft * 0.85), (r + 0.010, yi + ft + 0.004), (r + 0.003, yi + ft + 0.012),
        (tread(yi + ft + 0.024), yi + ft + 0.024),
        # conical tread to the outer chamfer
        (tread(tl), tl), (tread(yo - 0.006), yo - 0.006), (tread(yo) - 0.007, yo),
        (rr + 0.004, yo), (rr, yo - 0.004), (rr - 0.02, w1), (hub_r + 0.025, w1), (hub_r, h1), (0.0, h1),
    ]


def disc_ring(coll, M, r0, r1, y0, y1, n_bolts=12, bolt_r=None, fins=True, name="brake_disc"):
    """Ventilated brake disc ring between y0 and y1 (y1 = friction face),
    radius r0..r1, with bolt heads on the friction face."""
    prof = [(r0, y0), (r1, y0), (r1, y1 - 0.002), (r1 - 0.002, y1), (r0 + 0.002, y1), (r0, y1 - 0.002)]
    if y1 < y0:
        prof = [(a, b) for a, b in reversed(prof)]
    p = [bl.revolve(name, coll, prof, (0, 0, 0), "Y", 72, M["brake_disc"])]
    br = bolt_r or (r0 + r1) / 2
    s = 1 if y1 > y0 else -1
    for k in range(n_bolts):
        a = 2 * math.pi * (k + 0.5) / n_bolts
        p.append(bl.cyl("disc_bolt", coll, 0.012, 0.012, (br * math.cos(a), y1 + s * 0.005, br * math.sin(a)), "Y", 8,
                        M["steel_dark"]))
    return p


def wheelset(coll, M, gauge=1.435, r=0.43, axle_r=0.095, journal_y=1.00, journal_r=0.065, journal_w=0.20,
             discs="none", axle_discs=(), seg=72, **prof_kw):
    """Two wheels, axle (thicker wheel seats, tapered body) and journals.
    discs: 'wheel' = brake discs bolted to both faces of each wheel web
    (Shinkansen), 'none'.  axle_discs: y positions of axle-mounted
    ventilated discs.  Origin: axle centre (spin about Y)."""
    prof = wheel_profile(gauge, r, **prof_kw)
    w = bl.revolve("wheelR", coll, prof, (0, 0, 0), "Y", seg, M["wheel"])
    p = [w, bl.mirror_y(w, "wheelL")]
    yi = back_to_back(gauge) / 2
    rim_w = prof_kw.get("rim_w", 0.125)
    # axle: wheel seats, body with a slight taper, dust guard collar, journal
    ax = [(0.0, -journal_y + journal_w / 2), (journal_r + 0.025, -journal_y + journal_w / 2),
          (journal_r + 0.025, -journal_y + journal_w / 2 + 0.04), (axle_r + 0.012, -yi - rim_w - 0.01),
          (axle_r + 0.012, -yi + 0.02), (axle_r, -yi + 0.06), (axle_r - 0.008, 0.0), (axle_r, yi - 0.06),
          (axle_r + 0.012, yi - 0.02), (axle_r + 0.012, yi + rim_w + 0.01),
          (journal_r + 0.025, journal_y - journal_w / 2 - 0.04), (journal_r + 0.025, journal_y - journal_w / 2),
          (0.0, journal_y - journal_w / 2)]
    p.append(bl.revolve("axle", coll, ax, (0, 0, 0), "Y", 40, M["axle"]))
    for s in (-1, 1):
        p.append(bl.cyl("journal", coll, journal_r, journal_w, (0, s * journal_y, 0), "Y", 32, M["axle"]))
    if discs == "wheel":
        rr = r - prof_kw.get("rim_d", 0.072)
        wc = yi + rim_w * prof_kw.get("web_at", 0.45)
        wt = prof_kw.get("web_t", 0.034)
        r0, r1 = prof_kw.get("hub_r", 0.125) + 0.075, rr - 0.012
        for s in (-1, 1):
            p += [d for d in disc_ring(coll, M, r0, r1, s * (wc - wt / 2), s * (yi + 0.006), 16, name="wheel_disc")]
            p += [d for d in disc_ring(coll, M, r0, r1, s * (wc + wt / 2), s * (yi + rim_w - 0.004), 16,
                                       name="wheel_disc")]
    for y in axle_discs:
        p += disc_ring(coll, M, axle_r + 0.07, 0.36, y - 0.055, y + 0.055, 12, name="axle_disc")
        p.append(bl.cyl("disc_hub", coll, axle_r + 0.075, 0.13, (0, y, 0), "Y", 32, M["steel_dark"]))
    return p
