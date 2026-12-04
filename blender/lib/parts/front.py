"""Cab-end (front face) parts.

Local frame: origin on the face the part is mounted on, +X out of the face,
+Y across the car (left when facing forward along +X), +Z up."""
import math

from lib import bl


def gangway_frame(coll, M, w=0.94, h=2.07, iw=0.74, ih=1.93, i_z0=0.05, back=0.10, proud=0.035,
                  bolt_z0=0.19, bolt_pitch=0.36, n_bolts=6, top_bolts=(-0.22, 0.22)):
    """Flat stainless gangway (bellows) frame standing proud of the face.
    Origin: bottom centre of the frame on the face.  w/h outer size, iw/ih
    the opening starting i_z0 above the frame bottom."""
    outer = bl.rrect(w, h, 0.03, 4, 0.0, h / 2)
    inner = bl.rrect(iw, ih, 0.022, 4, 0.0, i_z0 + ih / 2)
    fr = bl.ring_prism("GangwayFrame", coll, outer, inner, "YZ", -back, proud, M["gangway_frame"])
    bl.bevel_mod(fr, 0.006, 2, 40)
    p = [fr]
    fy = (w + iw) / 4
    for k in range(n_bolts):
        for y in (-fy, fy):
            p.append(bl.cyl("bolt", coll, 0.010, 0.010, (proud + 0.004, y, bolt_z0 + k * bolt_pitch), "X", 8,
                            M["gangway_frame"]))
    for y in top_bolts:
        p.append(bl.cyl("bolt", coll, 0.010, 0.010, (proud + 0.004, y, (h + i_z0 + ih) / 2), "X", 8, M["gangway_frame"]))
    return p


def headlight_pair(coll, M, w=0.51, h=0.21, lamp_y=0.115, lamp_w=0.19, lamp_h=0.135):
    """Stainless bezel plate with two rectangular sealed-beam lamps side by
    side.  Origin: bezel centre on the face."""
    hw, hh = w / 2, h / 2
    bez = bl.ring_prism("HeadlightBezel", coll, bl.rrect(w, h, 0.022, 4), bl.rrect(w - 0.046, h - 0.046, 0.012, 4),
                        "YZ", -0.01, 0.016, M["stainless"])
    bl.bevel_mod(bez, 0.004, 2, 40)
    p = [bez,
         bl.box_minmax("HeadlightDivider", coll, (-0.01, -0.018, -hh + 0.02), (0.014, 0.018, hh - 0.02), M["stainless"],
                       bevel=0.003),
         bl.box_minmax("HeadlightBacking", coll, (-0.01, -hw + 0.02, -hh + 0.02), (0.004, hw - 0.02, hh - 0.02),
                       M["black_plastic"])]
    for y, z in ((-hw + 0.012, -hh + 0.012), (hw - 0.012, -hh + 0.012), (-hw + 0.012, hh - 0.012),
                 (hw - 0.012, hh - 0.012), (0.0, -hh + 0.012), (0.0, hh - 0.012)):
        p.append(bl.cyl("bezel_screw", coll, 0.006, 0.006, (0.018, y, z), "X", 8, M["chrome"]))
    lw, lh = lamp_w, lamp_h
    for y in (-lamp_y, lamp_y):
        p.append(bl.ring_prism("lamp_rubber", coll, bl.rrect(lw + 0.016, lh + 0.016, 0.014, 3, y, 0.0),
                               bl.rrect(lw - 0.008, lh - 0.008, 0.010, 3, y, 0.0), "YZ", 0.003, 0.017, M["rubber"]))
        p.append(bl.prism("lamp_reflector", coll, bl.rrect(lw - 0.004, lh - 0.004, 0.01, 3, y, 0.0), "YZ", 0.002, 0.006,
                          M["reflector"]))
        p.append(bl.prism("lamp_glow", coll, bl.rrect(lw - 0.016, lh - 0.016, 0.01, 3, y, 0.0), "YZ", 0.0065, 0.008,
                          M["headlight_emit"]))
        p.append(bl.prism("lamp_lens", coll, bl.rrect(lw - 0.006, lh - 0.006, 0.012, 3, y, 0.0), "YZ", 0.011, 0.016,
                          M["headlight_lens"]))
    return p


def boxed_display(coll, M, w, h, role, margin=0.03, depth=0.06, name="Display"):
    """Lamp / LED unit in a black housing, mounted behind the windscreen.
    Origin: centre of the front face of the lit panel."""
    return [bl.box(name + "_Housing", coll, (depth, w, h), (-0.007 - depth / 2, 0, 0), M["black_plastic"],
                   bevel=0.01 if margin <= 0.03 else 0.008),
            bl.box(name, coll, (0.01, w - margin, h - margin), (-0.005, 0, 0), M[role],
                   bevel=0.004 if margin <= 0.03 else 0.002)]


def tail_light(coll, M, w=0.18, h=0.09):
    return boxed_display(coll, M, w, h, "taillight", 0.03, name="TailLight")


def dest_led(coll, M, w=0.50, h=0.15):
    return boxed_display(coll, M, w, h, "dest_led", 0.04, name="DestLED")


def wiper(coll, M, arm=0.62, blade=0.45):
    """Parked wiper.  Origin: pivot on the face; the arm points along +Y,
    rotate about X to the parked angle."""
    return [bl.cyl("wiper_pivot", coll, 0.022, 0.035, (0.005, 0, 0), "X", 14, M["black_plastic"]),
            bl.curve_mesh("wiper_arm", coll, [(0.02, 0, 0), (0.02, arm, 0)], 0.008, M["black_plastic"], res=4),
            bl.curve_mesh("wiper_blade", coll, [(0.026, arm - blade, 0), (0.026, arm, 0)], 0.006, M["rubber"], res=4)]


def handhold(coll, M, w=0.44, h=0.05):
    """Recessed hand-hold / foot-step: dark pocket under a body-coloured
    overhanging lip with short end returns.  Origin: pocket centre on the face."""
    p = [bl.box("handhold_pocket", coll, (0.012, w, h), (-0.002, 0, 0), M["black_plastic"], bevel=0.004),
         bl.box("handhold_lip", coll, (0.024, w + 0.03, 0.014), (0.010, 0, h / 2 + 0.004), M["body"], bevel=0.005)]
    for sy in (-1, 1):
        p.append(bl.box("handhold_end", coll, (0.02, 0.014, h + 0.012), (0.008, sy * (w / 2 + 0.008), 0.003), M["body"],
                        bevel=0.004))
    return p


def skirt(coll, M, w=0.68, h=0.53, depth=0.395, plate_y=0.1):
    """Front lower cover box with a stiffening rib and an inspection plate.
    Origin: top front centre."""
    return [bl.box_minmax("Skirt", coll, (-depth - 0.005, -w / 2, -h), (-0.005, w / 2, 0.0), M["endbox"], bevel=0.015),
            bl.box("skirt_rib", coll, (0.01, w - 0.06, 0.03), (-0.002, 0, -0.43 * h / 0.53), M["endbox"], bevel=0.003),
            bl.box("inspection_plate", coll, (0.004, 0.16, 0.12), (-0.003, plate_y, -0.15 * h / 0.53), M["label_white"],
                   bevel=0.001)]


def corner_plate(coll, M, w=0.295, h=1.015, t=0.04, outer=1, r_low=0.07, bolt_pitch=0.25):
    """Bolted-on reinforcing plate over a lower front corner (KiHa 100-0
    level-crossing retrofit): a painted slab with a rounded lower outer
    corner, its outer edge face unpainted with a row of bolt heads.
    Origin: plate centre on the face; outer = +1 / -1: outer edge at +Y / -Y."""
    hw, hh = w / 2, h / 2
    pts = [(-hw * outer, -hh)]
    for i in range(7):                       # rounded lower outer corner
        a = math.radians(-90 + 90 * i / 6)
        pts.append((outer * (hw - r_low + r_low * math.cos(a)), -hh + r_low + r_low * math.sin(a)))
    pts += [(hw * outer, hh), (-hw * outer, hh)]
    if outer < 0:
        pts.reverse()
    plate = bl.prism("CornerPlate", coll, pts, "YZ", -0.003, t, M["body"])
    me = plate.data
    me.materials.append(M["plate_edge"])
    for f in me.polygons:                    # outer edge face(s), incl. the rounded corner
        if f.normal.y * outer > 0.3 and abs(f.normal.x) < 0.5:
            f.material_index = 1
    bl.bevel_mod(plate, 0.004, 2, 40)
    p = [plate]
    n = int((h - 0.2) / bolt_pitch) + 1
    for k in range(n):
        z = -hh + 0.12 + k * bolt_pitch
        p.append(bl.cyl("bolt", coll, 0.011, 0.012, (t / 2, outer * (hw + 0.004), z), "Y", 8, M["plate_edge"]))
    return p


def under_panel(coll, M, w=1.24, h=0.09, x0=-0.45, x1=-0.12):
    """Lower panel between the skirts.  Origin: face, top centre."""
    return [bl.box_minmax("FrontUnderPanel", coll, (x0, -w / 2, -h), (x1, w / 2, 0.0), M["underbody_gray"], bevel=0.01)]


def tightlock_coupler(coll, M, reach=0.25):
    """Tight-lock coupler with draft gear.  Origin: body end face at the
    coupler centre line; `reach` = coupler face ahead of the body end."""
    F = reach
    return [bl.box_minmax("DraftGear", coll, (-1.4, -0.2, -0.14), (-0.2, 0.2, 0.07), M["steel_dark"], bevel=0.02),
            bl.box_minmax("CouplerShank", coll, (-0.3, -0.09, -0.08), (0.12, 0.09, 0.08), M["coupler"], bevel=0.02),
            bl.box_minmax("CouplerHead", coll, (0.08, -0.19, -0.16), (F - 0.03, 0.19, 0.16), M["coupler"], bevel=0.025),
            bl.box_minmax("CouplerFace", coll, (F - 0.035, -0.17, -0.14), (F, 0.17, 0.14), M["coupler"], bevel=0.01),
            bl.cyl("GuidePin", coll, 0.05, 0.10, (F + 0.04, 0.085, 0.0), "X", 16, M["coupler"], r2=0.02),
            bl.cyl("Funnel", coll, 0.065, 0.02, (F + 0.005, -0.085, 0.0), "X", 16, M["black_plastic"])]


def electric_coupler(coll, M, reach=0.25):
    """Electric coupler under the mechanical coupler (same origin)."""
    F = reach
    return [bl.box_minmax("ElecCoupler", coll, (0.05, -0.17, -0.35), (F - 0.02, 0.17, -0.18), M["coupler"], bevel=0.015),
            bl.box_minmax("ElecCouplerCover", coll, (F - 0.025, -0.15, -0.33), (F - 0.005, 0.15, -0.20),
                          M["black_plastic"], bevel=0.006),
            bl.box_minmax("ElecCouplerArm", coll, (-0.3, -0.05, -0.28), (0.08, 0.05, -0.13), M["steel_dark"], bevel=0.01)]


def air_hose(coll, M, lean=1.0):
    """Brake-pipe hose hanging from its cock.  Origin: the cock; the hose
    swings forward and leans towards -Y*lean."""
    return [bl.curve_mesh("AirHose", coll, [(0, 0, 0), (0.20, 0, -0.02), (0.27, -0.016 * lean, -0.16),
                                            (0.25, -0.032 * lean, -0.28)], 0.022, M["rubber"], bezier=True, res=8),
            bl.cyl("AirCock", coll, 0.03, 0.06, (0, 0, 0), "X", 12, M["steel_dark"])]


def step_plate(coll, M, w=0.20, d=0.34):
    """Small foot step plate.  Origin: plate centre."""
    return [bl.box("FrontStep", coll, (w, d, 0.012), (0, 0, 0), M["steel_dark"], bevel=0.003)]


def gangway_door(coll, M, hw=0.35, h=1.90, ww=0.22, wz0=0.84, wz1=1.76, back=(0.075, 0.035)):
    """Gangway door set in the gangway frame.  Origin: door bottom centre on
    the face the frame stands on.  Returns {leaf, glass, gasket, footplate}
    (lists of pieces, all in the same frame)."""
    wc, wh = (wz0 + wz1) / 2, wz1 - wz0
    b0, b1 = back
    leaf = bl.ring_prism("GangwayDoor", coll, bl.rrect(2 * hw, h, 0.03, 4, 0.0, h / 2),
                         bl.rrect(2 * ww, wh, 0.07, 4, 0.0, wc), "YZ", -b0, -b1, M["gangdoor"])
    hinges = [bl.cyl("doorhinge", coll, 0.014, 0.12, (-0.03, -hw + 0.01, z), "Z", 10, M["steel_dark"])
              for z in (0.31, 1.71)]
    handle = bl.box("handle", coll, (0.03, 0.03, 0.16), (-0.02, hw - 0.075, 1.06), M["chrome"], bevel=0.008)
    glass = bl.prism("GangwayDoorGlass", coll, bl.rrect(2 * ww + 0.04, wh + 0.04, 0.09, 4, 0.0, wc), "YZ",
                     -b0 + 0.01, -b0 + 0.017, M["glass_side"])
    gasket = bl.ring_prism("GangwayDoorGasket", coll, bl.rrect(2 * ww + 0.02, wh + 0.02, 0.08, 4, 0.0, wc),
                           bl.rrect(2 * ww - 0.02, wh - 0.02, 0.06, 4, 0.0, wc), "YZ", -b0 + 0.005, -b1 + 0.005,
                           M["rubber"])
    plate = bl.prism("GangwayFootPlate", coll, bl.rrect(0.60, 0.34, 0.05, 4, 0.0, 0.20), "YZ", -0.04, -0.005,
                     M["gangdoor"])
    bl.bevel_mod(plate, 0.006, 2, 40)
    fp = [plate, bl.cyl("hinge", coll, 0.018, 0.6, (-0.02, 0.0, 0.04), "Y", 12, M["steel_dark"])]
    fp += [bl.cyl("fp_bolt", coll, 0.009, 0.008, (-0.002, y, 0.30), "X", 8, M["steel_dark"])
           for y in (-0.24, -0.08, 0.08, 0.24)]
    return {"leaf": [leaf, handle] + hinges, "glass": [glass], "gasket": [gasket], "footplate": fp}
