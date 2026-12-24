"""High-speed (Shinkansen) bolsterless bogie parts and a bogie assembler.

Modelled on the E2/E5/E7 family (TR7010 trailer and DT211 motor bogies of
the E7 series): welded H frame with deep box side frames lowered in the
middle for the diaphragm air springs, axle-beam (軸梁式) axle boxes with
double coil springs and vertical dampers, wheel-mounted disc brakes with
calipers, yaw dampers to the body on both sides, lateral damper, single
traction link, ATC pickup coils on the leading bogie, and for the motor
bogie frame-hung traction motors with WN couplings and gear units.

Frames (metres): bogie origin at the bogie centre on top of rail, +X
towards the car end the bogie is nearest to; parts have the origins given
in their docstrings.  All sizes come from a parameter dict (`params()`),
so the same builders give other gauges / wheel sizes.
"""
import math

from mathutils import Vector

from lib import bl, parts
from lib.parts import wheelset as WS

at = parts.at


def params(**kw):
    P = dict(gauge=1.435, wheel_r=0.43, wheelbase=2.50, journal_y=1.00, frame_y=1.00, airspring_y=1.18,
             frame_half=1.56, frame_w=0.22, end_bottom=0.765, end_top=0.905, mid_bottom=0.40, mid_top=0.665,
             transom_x=0.30, spring_h=0.17, yaw_y=1.43, yaw_z=0.78, yaw_len=0.86)
    P.update(kw)
    return P


def _sideframe_outline(P):
    """Side frame in the XZ plane (closed loop): high ends over the axle
    springs, deep lowered middle carrying the air spring."""
    L, a = P["frame_half"], P["wheelbase"] / 2
    eb, et, mb, mt = P["end_bottom"], P["end_top"], P["mid_bottom"], P["mid_top"]
    xs = [-L, -(a + 0.25), -(a - 0.22), -(a - 0.55), -0.42, 0.42, a - 0.55, a - 0.22, a + 0.25, L]
    tz = [et - 0.03, et, et, mt + 0.06, mt, mt, mt + 0.06, et, et, et - 0.03]
    bz = [eb + 0.03, eb, eb, mb + 0.10, mb, mb, mb + 0.10, eb, eb, eb + 0.03]
    top = list(zip(xs, tz))
    bot = list(zip(xs, bz))

    def smooth(pts):
        """Ease the drops with intermediate points (cosine)."""
        out = []
        for (x0, z0), (x1, z1) in zip(pts[:-1], pts[1:]):
            n = 6 if abs(z1 - z0) > 0.05 else 1
            for i in range(n):
                t = i / n
                w = 0.5 - 0.5 * math.cos(math.pi * t)
                out.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * w))
        out.append(pts[-1])
        return out
    return smooth(top)[::-1] + smooth(bot)


def frame(coll, M, P):
    """Welded H frame: box side frames, two box transoms, air-spring seats,
    brackets for the yaw dampers, lateral damper, traction link, brake
    calipers and the axle-beam pivots.  Origin: bogie centre on rail."""
    F = M["bogie_frame"]
    yf, fw, a = P["frame_y"], P["frame_w"], P["wheelbase"] / 2
    p = []
    outline = _sideframe_outline(P)
    for s in (-1, 1):
        sf = bl.prism("sideframe", coll, outline, "XZ", s * yf - fw / 2, s * yf + fw / 2, F)
        bl.bevel_mod(sf, 0.02, 2, 30)
        p.append(sf)
        # air-spring seat (outboard extension of the lowered middle)
        p.append(bl.box_minmax("airspring_seat", coll, (-0.36, min(s * (yf - fw / 2), s * (P["airspring_y"] + 0.30)),
                                                       P["mid_top"] - 0.10),
                               (0.36, max(s * (yf - fw / 2), s * (P["airspring_y"] + 0.30)), P["mid_top"]), F, bevel=0.03))
        # stiffening ribs on the outer face
        for x in (-0.25, 0.25):
            p.append(bl.box("rib", coll, (0.025, 0.03, P["mid_top"] - P["mid_bottom"] - 0.04),
                            (x, s * (yf + fw / 2 + 0.012), (P["mid_top"] + P["mid_bottom"]) / 2), F))
        # yaw damper bracket (bogie side) on the outer face
        p.append(bl.box("yaw_bracket", coll, (0.16, P["yaw_y"] - yf - fw / 2 + 0.02, 0.18),
                        (-0.02, s * (yf + fw / 2 + (P["yaw_y"] - yf - fw / 2) / 2), P["yaw_z"]), F, bevel=0.015))
        # axle-beam pivot brackets (both axles)
        for ax in (-a, a):
            sx = 1 if ax > 0 else -1
            p.append(bl.box("beam_bracket", coll, (0.16, fw + 0.06, 0.20),
                            (ax - sx * 0.52, s * yf, P["mid_bottom"] + 0.16), F, bevel=0.02))
            # spring cap seat under the frame end
            p.append(bl.cyl("spring_cap", coll, 0.13, 0.03, (ax, s * yf, P["end_bottom"] - 0.015), "Z", 32, F))
            # caliper hanger
            p.append(bl.box("caliper_hanger", coll, (0.10, 0.10, 0.16),
                            (ax - sx * 0.30, s * (P["gauge"] / 2 + 0.05), P["mid_top"] - 0.02), F, bevel=0.01))
    for tx in (-P["transom_x"], P["transom_x"]):
        p.append(bl.box("transom", coll, (0.22, 2 * yf - fw + 0.02, 0.20), (tx, 0, P["mid_bottom"] + 0.15), F,
                        bevel=0.025))
        # motor / brake equipment lugs on the transom
        for y in (-0.45, 0.45):
            p.append(bl.box("transom_lug", coll, (0.08, 0.10, 0.10), (tx + (0.15 if tx > 0 else -0.15), y,
                                                                       P["mid_bottom"] + 0.18), F, bevel=0.01))
    # longitudinal stiffeners between the transoms, traction link and lateral damper brackets
    for y in (-0.30, 0.30):
        p.append(bl.box("stringer", coll, (2 * P["transom_x"], 0.08, 0.14), (0, y, P["mid_bottom"] + 0.14), F))
    p.append(bl.box("link_bracket", coll, (0.14, 0.20, 0.16), (P["transom_x"] + 0.16, 0.18, P["mid_bottom"] + 0.20), F,
                    bevel=0.015))
    p.append(bl.box("latdamper_bracket", coll, (0.12, 0.14, 0.18), (-0.05, -0.62, P["mid_bottom"] + 0.28), F,
                    bevel=0.015))
    return p


def air_spring(coll, M, r=0.33, h=0.22):
    """Diaphragm air spring: rubber bellows, upper plate with the levelling
    valve arm, lower seat.  Origin: seat bottom centre (on the frame)."""
    prof = [(0.0, 0.0), (r * 0.70, 0.0), (r * 0.80, 0.02), (r * 0.95, 0.06), (r, 0.10), (r * 0.98, 0.14),
            (r * 0.90, 0.18), (r * 0.82, h - 0.02), (0.0, h - 0.02)]
    p = [bl.revolve("airspring", coll, prof, (0, 0, 0), "Z", 48, M["rubber"]),
         bl.cyl("airspring_plate", coll, r * 0.92, 0.03, (0, 0, h), "Z", 48, M["bogie"], bevel=0.006),
         bl.cyl("airspring_seat", coll, r * 0.75, 0.03, (0, 0, 0.012), "Z", 48, M["bogie"]),
         bl.box("levelling_arm", coll, (0.30, 0.03, 0.02), (0.18, r + 0.04, h - 0.03), M["steel_dark"]),
         bl.curve_mesh("levelling_rod", coll, [(0.32, r + 0.04, h - 0.03), (0.32, r + 0.04, -0.12)], 0.008,
                       M["steel_dark"])]
    return p


def axle_box(coll, M, P, side=1, inboard=1):
    """Axle-beam axle box.  side: +1 cover on the +Y face; inboard: +1 the
    beam points to -X (box on the +X axle).  Housing with bolted end
    cover and axle-end sensor, beam with its rubber-bushed pivot, double
    coil spring under the frame end, vertical axle damper on the outboard
    side.  Origin: axle centre."""
    B, S = M["bogie"], M["steel_dark"]
    sh = P["spring_h"]
    top = P["end_bottom"] - P["wheel_r"] - 0.03          # spring top (under the cap)
    s0 = top - sh                                      # spring seat on the box
    p = [bl.cyl("axlebox", coll, 0.135, 0.23, (0, 0, 0), "Y", 40, B, bevel=0.015),
         bl.box("axlebox_top", coll, (0.30, 0.22, s0 - 0.05), (0, 0, (s0 + 0.05) / 2), B, bevel=0.02),
         bl.cyl("axlebox_cover", coll, 0.118, 0.035, (0, side * 0.13, 0), "Y", 40, B, bevel=0.008),
         bl.box("axle_end_sensor", coll, (0.16, 0.07, 0.13), (0.0, side * 0.17, 0.02), B, bevel=0.012)]
    for k in range(8):
        a = 2 * math.pi * k / 8
        p.append(bl.cyl("cover_bolt", coll, 0.011, 0.02, (0.098 * math.cos(a), side * 0.155, 0.098 * math.sin(a)), "Y",
                        8, S))
    # beam to the pivot (toward the bogie centre) + rubber bush
    bx = -inboard * 0.52
    p.append(bl.prism("axle_beam", coll, [(0, -0.12), (bx * 0.6, -0.10), (bx, 0.07), (bx, 0.20), (bx * 0.6, 0.10),
                                          (0, 0.06)], "XZ", -0.07, 0.07, B, bevel=0.012))
    p.append(bl.cyl("beam_bush", coll, 0.075, 0.18, (bx, 0, P["mid_bottom"] + 0.16 - P["wheel_r"]), "Y", 28, M["rubber"]))
    p.append(bl.cyl("beam_pin", coll, 0.035, 0.24, (bx, 0, P["mid_bottom"] + 0.16 - P["wheel_r"]), "Y", 16, S))
    # double coil spring (outer + inner, opposite hand)
    p.append(bl.cyl("spring_seat", coll, 0.12, 0.02, (0, 0, s0 + 0.01), "Z", 32, B))
    p.append(bl.curve_mesh("axle_spring_outer", coll, bl.helix_pts((0, 0, s0 + 0.02 + sh / 2), 0.095, sh - 0.02, 4.2, 20),
                           0.019, M["spring"], res=6))
    pts = bl.helix_pts((0, 0, s0 + 0.02 + sh / 2), 0.058, sh - 0.02, 5.5, 18)
    p.append(bl.curve_mesh("axle_spring_inner", coll, [(x, -y, z) for x, y, z in pts], 0.012, M["spring"], res=6))
    # vertical axle damper on the outboard side
    ox = inboard * 0.26
    p += [bl.cyl("axle_damper", coll, 0.038, 0.22, (ox, 0, 0.16), "Z", 20, M["damper"], bevel=0.006),
          bl.cyl("axle_damper_rod", coll, 0.018, 0.10, (ox, 0, 0.32), "Z", 12, M["chrome"]),
          bl.box("axle_damper_lug", coll, (0.10, 0.06, 0.05), (ox * 0.75, 0, 0.05), B)]
    return p


def caliper(coll, M, P, inboard=1):
    """Disc-brake caliper straddling a wheel with wheel-mounted discs: pad
    holders on both faces, bridge over the rim, cylinder housing.  Origin:
    axle centre, in the wheel's web plane; it sits on the bogie-centre side
    (inboard +1: towards -X)."""
    B = M["bogie"]
    th = math.radians(58)
    d = Vector((-inboard * math.cos(th), 0, math.sin(th)))
    p = []
    for s in (-1, 1):
        c = d * 0.285 + Vector((0, s * 0.072, 0))
        p.append(bl.box("caliper_arm", coll, (0.12, 0.05, 0.30), tuple(c + d * 0.08), B, bevel=0.012,
                        rot=(0.0, -inboard * (math.pi / 2 - th), 0.0)))
        p.append(bl.box("brake_pad", coll, (0.09, 0.02, 0.16), tuple(d * 0.29 + Vector((0, s * 0.053, 0))),
                        M["brake_shoe"], rot=(0.0, -inboard * (math.pi / 2 - th), 0.0)))
    br = d * 0.50
    p.append(bl.box("caliper_bridge", coll, (0.14, 0.22, 0.08), tuple(br), B, bevel=0.015,
                    rot=(0.0, -inboard * (math.pi / 2 - th), 0.0)))
    p.append(bl.cyl("caliper_cylinder", coll, 0.06, 0.09, tuple(d * 0.34 + Vector((0, 0.13, 0))), "Y", 20, B,
                    bevel=0.008))
    return p


def yaw_damper(coll, M, length=0.86):
    """Yaw damper from the bogie bracket (origin, eye centre) to the body
    bracket at -X: damper body with dust bellows, rod-end eyes."""
    D, R = M["damper"], M["rubber"]
    p = [bl.cyl("yaw_eye", coll, 0.05, 0.06, (0, 0, 0), "Y", 20, D),
         bl.cyl("yaw_eye", coll, 0.05, 0.06, (-length, 0, 0), "Y", 20, D),
         bl.cyl("yaw_body", coll, 0.058, length * 0.50, (-length * 0.68, 0, 0), "X", 28, D, bevel=0.008),
         bl.cyl("yaw_cap", coll, 0.064, 0.04, (-length * 0.42, 0, 0), "X", 28, D, bevel=0.006)]
    # bellows over the rod
    n = 9
    x0, x1 = -length * 0.40, -0.07
    prof = []
    for i in range(n * 2 + 1):
        x = x0 + (x1 - x0) * i / (n * 2)
        prof.append((0.052 if i % 2 == 0 else 0.062, x))
    prof = [(0.0, x0)] + prof + [(0.0, x1)]
    p.append(bl.revolve("yaw_bellows", coll, prof, (0, 0, 0), "X", 24, R))
    p.append(bl.box("yaw_body_bracket", coll, (0.12, 0.14, 0.16), (-length - 0.02, 0, 0.06), M["bogie_frame"], bevel=0.01))
    return p


def lateral_damper(coll, M, length=0.55):
    """Lateral damper along +Y from the frame bracket (origin)."""
    D = M["damper"]
    return [bl.cyl("lat_damper", coll, 0.042, length * 0.6, (0, length * 0.35, 0), "Y", 20, D, bevel=0.006),
            bl.cyl("lat_rod", coll, 0.018, length * 0.35, (0, length * 0.80, 0), "Y", 12, M["chrome"]),
            bl.cyl("lat_eye", coll, 0.04, 0.05, (0, 0, 0), "X", 16, D),
            bl.cyl("lat_eye", coll, 0.04, 0.05, (0, length, 0), "X", 16, D)]


def centre_pin(coll, M, P, body_z=1.0):
    """Centre pin hanging from the body with the single traction link to
    the frame bracket (+X) and the lateral stops.  Origin: bogie centre
    on rail (the pin is part of the body but travels with the bogie)."""
    S, R = M["steel_dark"], M["rubber"]
    z0 = P["mid_bottom"] + 0.08
    return [bl.box("centre_pin", coll, (0.20, 0.24, body_z - z0), (0, 0, (body_z + z0) / 2), S, bevel=0.02),
            bl.box("lateral_stop", coll, (0.14, 0.06, 0.12), (0, 0.16, z0 + 0.18), R, bevel=0.01),
            bl.box("lateral_stop", coll, (0.14, 0.06, 0.12), (0, -0.16, z0 + 0.18), R, bevel=0.01),
            bl.cyl("traction_link", coll, 0.04, P["transom_x"] + 0.16, ((P["transom_x"] + 0.16) / 2, 0.18, z0 + 0.12),
                   "X", 16, S),
            bl.cyl("link_bush", coll, 0.06, 0.12, (0.0, 0.18, z0 + 0.12), "Y", 20, R),
            bl.cyl("link_bush", coll, 0.06, 0.12, (P["transom_x"] + 0.16, 0.18, z0 + 0.12), "Y", 20, R)]


def atc_pickup(coll, M, P):
    """ATC receiver coils ahead of the leading axle, one over each rail,
    hung from a cross beam on the axle boxes.  Origin: on the bogie centre
    line, at the beam (x of the beam, z = 0)."""
    S, B = M["steel_dark"], M["bogie"]
    y = P["journal_y"]
    p = [bl.box("atc_beam", coll, (0.08, 2 * y + 0.10, 0.08), (0, 0, 0.46), B, bevel=0.01)]
    for s in (-1, 1):
        yr = s * (P["gauge"] / 2 + 0.035)
        p += [bl.box("atc_hanger", coll, (0.05, 0.05, 0.26), (0.0, yr, 0.31), S),
              bl.box("atc_coil", coll, (0.30, 0.16, 0.09), (0.0, yr, 0.16), M["black_plastic"], bevel=0.015),
              bl.box("atc_coil_mount", coll, (0.10, 0.18, 0.03), (0.0, yr, 0.215), S)]
    return p


def traction_motor(coll, M, r=0.26, length=0.52):
    """Frame-hung traction motor (MT207 class), axis along Y, with mounting
    lugs to the transom (towards -X), terminal box and cooling inlet.
    Origin: motor centre."""
    B = M["bogie"]
    p = [bl.cyl("motor", coll, r, length, (0, 0, 0), "Y", 48, B, bevel=0.02),
         bl.cyl("motor_end", coll, r * 0.80, 0.05, (0, length / 2 + 0.02, 0), "Y", 40, B, bevel=0.01),
         bl.cyl("motor_end", coll, r * 0.70, 0.06, (0, -length / 2 - 0.02, 0), "Y", 40, B, bevel=0.01),
         bl.box("motor_lug", coll, (0.16, 0.12, 0.10), (-r - 0.04, 0.16, 0.10), B, bevel=0.012),
         bl.box("motor_lug", coll, (0.16, 0.12, 0.10), (-r - 0.04, -0.16, 0.10), B, bevel=0.012),
         bl.box("terminal_box", coll, (0.14, 0.18, 0.10), (0.05, -0.05, r + 0.03), B, bevel=0.012),
         bl.box("cooling_inlet", coll, (0.20, 0.22, 0.06), (-0.10, 0.05, r + 0.01), B, bevel=0.012)]
    for k in range(10):
        y = -length / 2 + 0.05 + k * (length - 0.10) / 9
        p.append(bl.cyl("motor_rib", coll, r + 0.008, 0.012, (0, y, 0), "Y", 48, B))
    return p


def wn_coupling(coll, M, length=0.15, r=0.10):
    """WN gear coupling between motor shaft and pinion, axis Y.  Origin:
    coupling centre."""
    return [bl.cyl("wn_sleeve", coll, r, length * 0.6, (0, 0, 0), "Y", 32, M["coupling"], bevel=0.01),
            bl.cyl("wn_flange", coll, r * 1.15, 0.025, (0, -length / 2, 0), "Y", 32, M["steel_dark"]),
            bl.cyl("wn_flange", coll, r * 1.15, 0.025, (0, length / 2, 0), "Y", 32, M["steel_dark"])]


def gear_unit(coll, M, centre_dist=0.42, gear_r=0.31, width=0.20, outward=1):
    """Gear unit on the axle: gear case around the large gear, pinion
    bearing towards the motor at -X*outward, torque-reaction link.
    Origin: axle centre, gear plane."""
    G = M["gearbox"]
    cx = -outward * centre_dist
    p = [bl.cyl("gear_case", coll, gear_r + 0.04, width, (0, 0, 0), "Y", 48, G, bevel=0.02),
         bl.box("gear_case_neck", coll, (centre_dist, width, 0.30), (cx / 2, 0, 0.0), G, bevel=0.03),
         bl.cyl("pinion_case", coll, 0.15, width + 0.04, (cx, 0, 0), "Y", 32, G, bevel=0.015),
         bl.cyl("oil_gauge", coll, 0.03, 0.03, (0.10 * outward, width / 2 + 0.01, -0.18), "Y", 12, M["chrome"]),
         bl.box("reaction_link", coll, (0.05, 0.05, 0.36), (cx - outward * 0.05, 0, 0.30), M["steel_dark"])]
    for k in range(12):
        a = 2 * math.pi * k / 12
        p.append(bl.cyl("case_bolt", coll, 0.012, 0.02, ((gear_r + 0.02) * math.cos(a), width / 2 + 0.008,
                                                          (gear_r + 0.02) * math.sin(a)), "Y", 8, M["steel_dark"]))
    return p


def earth_device(coll, M):
    """Axle-end earth return brush housing on an axle-box cover.  Origin:
    axle centre, on the cover face (+Y out)."""
    return [bl.cyl("earth_housing", coll, 0.07, 0.07, (0, 0.035, 0), "Y", 24, M["bogie"], bevel=0.008),
            bl.curve_mesh("earth_cable", coll, [(0.0, 0.07, 0.0), (0.06, 0.09, 0.10), (0.05, 0.06, 0.35)], 0.012,
                          M["conduit"], bezier=True)]


# ---------------------------------------------------------------------------
# assembler
# ---------------------------------------------------------------------------

def _other(name):
    if name.endswith("_L"):
        return name[:-2] + "_R"
    if name.endswith("_R"):
        return name[:-2] + "_L"
    return name


def build(car, name, matrix, P, src, powered=False, atc=False, kind="TR7010", cat="bogies", body_z=1.0):
    """Place one bogie on `car` (lib.car.Car): frame object `name` at
    `matrix` (bogie origin; rotate 180 deg about Z for the bogie at the
    other car end), parts as children.  `src` caches the first object of
    each part type so further bogies share meshes.  Returns the frame."""
    M, C = car.M, car.coll(cat)
    R, a = P["wheel_r"], P["wheelbase"] / 2
    yf, ya = P["journal_y"], P["airspring_y"]
    rot = abs(matrix.to_euler().z) > 1.0                # turned bogie: names use the car side

    def nm(sub):
        return f"{name}_{_other(sub) if rot else sub}"

    def put(key, sub, builder, ml, parent, **meta):
        if key not in src:
            src[key] = car.part(nm(sub), builder(), cat, matrix @ ml, kind=key, parent=parent, **meta)
            return src[key]
        return car.copy(src[key], nm(sub), matrix @ ml, parent=parent, **meta)

    fkey = f"BogieFrame_{kind}"
    if fkey not in src:
        fr = src[fkey] = car.part(name, frame(C, M, P), cat, matrix, kind=fkey, bogie_frame=True)
    else:
        fr = car.copy(src[fkey], name, matrix, bogie_frame=True)
    fr["bogie_frame"] = True
    fr["bogie_type"] = kind
    wkey = f"Wheelset_{'M' if powered else 'T'}"
    for i, ax in enumerate((a, -a)):
        put(wkey, f"Wheelset{i + 1}", lambda: WS.wheelset(C, M, P["gauge"], R, journal_y=yf, discs="wheel",
                                                                         axle_discs=P.get("axle_discs", ())),
            at((ax, 0, R)), fr, wheelset=True)
    # axle boxes (cover outward), calipers on every wheel (bogie-centre side)
    for ax in (a, -a):
        i = 1 if ax > 0 else 2
        r180 = 0 if ax > 0 else 180
        put("AxleBox_PlusY", f"AxleBox_{i}L" if ax > 0 else f"AxleBox_{i}R", lambda: axle_box(C, M, P, 1, 1),
            at((ax, yf if ax > 0 else -yf, R), r180), fr)
        put("AxleBox_MinusY", f"AxleBox_{i}R" if ax > 0 else f"AxleBox_{i}L", lambda: axle_box(C, M, P, -1, 1),
            at((ax, -yf if ax > 0 else yf, R), r180), fr)
        web = WS.back_to_back(P["gauge"]) / 2 + 0.125 * 0.45
        for s, sd in ((1, "L"), (-1, "R")):
            put("BrakeCaliper", f"Caliper_{i}{sd}", lambda: caliper(C, M, P, 1), at((ax, s * web, R), r180), fr)
    for s, sd in ((1, "L"), (-1, "R")):
        put("AirSpring", f"AirSpring_{sd}", lambda: air_spring(C, M), at((0, s * ya, P["mid_top"])), fr)
    # yaw dampers: +Y side towards -X (car centre side), point-symmetric on -Y
    put("YawDamper", "YawDamper_L", lambda: yaw_damper(C, M, P["yaw_len"]), at((-0.02, P["yaw_y"], P["yaw_z"])), fr)
    put("YawDamper", "YawDamper_R", lambda: yaw_damper(C, M, P["yaw_len"]), at((0.02, -P["yaw_y"], P["yaw_z"]), 180), fr)
    put("LateralDamper", "LateralDamper", lambda: lateral_damper(C, M), at((-0.05, -0.62, P["mid_bottom"] + 0.28)), fr)
    put("CentrePin", "CentrePin", lambda: centre_pin(C, M, P, body_z), at((0, 0, 0)), fr)
    put("EarthDevice", "EarthDevice_1L", lambda: earth_device(C, M), at((a, yf + 0.148, R)), fr)
    put("EarthDevice", "EarthDevice_2R", lambda: earth_device(C, M), at((-a, -yf - 0.148, R), 180), fr)
    if atc:
        put("ATC_Pickup", "ATC_Pickup", lambda: atc_pickup(C, M, P), at((a + 0.42, 0, 0)), fr)
    if powered:
        cd = 0.42
        for ax, sgn, i in ((a, 1, 1), (-a, -1, 2)):
            r180 = 0 if sgn > 0 else 180
            gy = sgn * 0.42                       # gear plane (point-symmetric)
            xm = ax - sgn * cd
            put("GearUnit", f"GearUnit{i}", lambda: gear_unit(C, M, cd, outward=1), at((ax, gy, R), r180), fr)
            put("WNCoupling", f"WNCoupling{i}", lambda: wn_coupling(C, M), at((xm, sgn * 0.235, R + 0.0)), fr)
            put("TractionMotor", f"TractionMotor{i}", lambda: traction_motor(C, M), at((xm, sgn * -0.10, R + 0.02), r180),
                fr)
    return fr
