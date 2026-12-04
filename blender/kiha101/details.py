"""Front-end, side and roof details for KiHa 101."""
import math

import bmesh
from mathutils import Matrix, Vector

from lib import bl
from kiha101 import spec as S
from kiha101.body import side_plate, _conform_side

ROT180 = Matrix.Rotation(math.pi, 4, "Z")


def _both_ends(objs):
    """Duplicate a list of end-B objects to end A (point symmetry)."""
    out = list(objs)
    for o in objs:
        out.append(bl.point_symmetric(o))
    return out


# ---------------------------------------------------------------------------
# front end (built for end B, then point-mirrored to end A)
# ---------------------------------------------------------------------------

def front_end(coll, M):
    X = S.XE                 # face of the window panels
    XB = S.XE + S.BAND_D     # face of the raised centre band (gangway, headlights)
    parts = []
    # gangway frame (幌枠): wide, flat, unpainted stainless frame standing
    # proud of the face; bellows-mounting bolts down both sides
    hw, z0, z1 = S.GANG_OUT
    iw, iz0, iz1 = S.GANG_IN
    outer = bl.rrect(2 * hw, z1 - z0, 0.03, 4, 0.0, (z0 + z1) / 2)
    inner = bl.rrect(2 * iw, iz1 - iz0, 0.022, 4, 0.0, (iz0 + iz1) / 2)
    fr = bl.ring_prism("GangwayFrame", coll, outer, inner, "YZ", XB - 0.10, XB + 0.035, M["gangway_frame"])
    bl.bevel_mod(fr, 0.006, 2, 40)
    parts.append(fr)
    fy = (hw + iw) / 2
    for z in [1.32 + i * 0.36 for i in range(6)]:
        for y in (-fy, fy):
            parts.append(bl.cyl("bolt", coll, 0.010, 0.010, (XB + 0.039, y, z), "X", 8, M["gangway_frame"]))
    for y in (-0.22, 0.22):
        parts.append(bl.cyl("bolt", coll, 0.010, 0.010, (XB + 0.039, y, (z1 + iz1) / 2), "X", 8, M["gangway_frame"]))

    # headlights: a stainless bezel plate on the raised centre band with two
    # rectangular sealed-beam lamps side by side (photo: 101-2, 2019)
    hw, hz0, hz1 = S.HEADLIGHT
    hc = (hz0 + hz1) / 2
    ly, lw, lh = S.HEADLIGHT_LAMP
    bez = bl.ring_prism("HeadlightBezel", coll, bl.rrect(2 * hw, hz1 - hz0, 0.022, 4, 0.0, hc),
                        bl.rrect(2 * hw - 0.046, hz1 - hz0 - 0.046, 0.012, 4, 0.0, hc), "YZ",
                        XB - 0.01, XB + 0.016, M["stainless"])
    bl.bevel_mod(bez, 0.004, 2, 40)
    parts.append(bez)
    parts.append(bl.box_minmax("HeadlightDivider", coll, (XB - 0.01, -0.018, hz0 + 0.02), (XB + 0.014, 0.018, hz1 - 0.02),
                               M["stainless"], bevel=0.003))
    parts.append(bl.box_minmax("HeadlightBacking", coll, (XB - 0.01, -hw + 0.02, hz0 + 0.02),
                               (XB + 0.004, hw - 0.02, hz1 - 0.02), M["black_plastic"]))
    for y, z in ((-hw + 0.012, hz0 + 0.012), (hw - 0.012, hz0 + 0.012), (-hw + 0.012, hz1 - 0.012),
                 (hw - 0.012, hz1 - 0.012), (0.0, hz0 + 0.012), (0.0, hz1 - 0.012)):
        parts.append(bl.cyl("bezel_screw", coll, 0.006, 0.006, (XB + 0.018, y, z), "X", 8, M["chrome"]))
    for y in (-ly, ly):
        parts.append(bl.ring_prism("lamp_rubber", coll, bl.rrect(lw + 0.016, lh + 0.016, 0.014, 3, y, hc),
                                   bl.rrect(lw - 0.008, lh - 0.008, 0.010, 3, y, hc), "YZ", XB + 0.003, XB + 0.017,
                                   M["rubber"]))
        parts.append(bl.prism("lamp_reflector", coll, bl.rrect(lw - 0.004, lh - 0.004, 0.01, 3, y, hc), "YZ",
                              XB + 0.002, XB + 0.006, M["reflector"]))
        parts.append(bl.prism("lamp_glow", coll, bl.rrect(lw - 0.016, lh - 0.016, 0.01, 3, y, hc), "YZ",
                              XB + 0.0065, XB + 0.008, M["headlight_emit"]))
        # lens: one clean glass slab (no touching glass volumes)
        parts.append(bl.prism("lamp_lens", coll, bl.rrect(lw - 0.006, lh - 0.006, 0.012, 3, y, hc), "YZ",
                              XB + 0.011, XB + 0.016, M["headlight_lens"]))

    # tail lights (red LED units) behind the glass in the outer top corners of
    # both front windows, and the destination LED in the +Y window
    wz1 = S.FRONT_WIN_Z[1]
    for (y0, y1), outer_y in zip(S.FRONT_WIN, (-1, 1)):
        ty = (y0 + 0.13) if outer_y < 0 else (y1 - 0.13)
        parts.append(bl.box("TailLightHousing", coll, (0.06, 0.18, 0.09), (X - 0.12, ty, wz1 - 0.13), M["black_plastic"],
                            bevel=0.01))
        parts.append(bl.box("TailLight", coll, (0.01, 0.15, 0.06), (X - 0.088, ty, wz1 - 0.13), M["taillight"],
                            bevel=0.004))
    y0, y1 = S.FRONT_WIN[1]
    parts.append(bl.box("DestLED_Housing", coll, (0.06, 0.50, 0.15), (X - 0.12, y0 + 0.32, wz1 - 0.12),
                        M["black_plastic"], bevel=0.008))
    parts.append(bl.box("DestLED", coll, (0.01, 0.46, 0.11), (X - 0.088, y0 + 0.32, wz1 - 0.12), M["dest_led"],
                        bevel=0.002))
    # wipers (parked, one per window)
    for (y0, y1), sgn in zip(S.FRONT_WIN, (-1, 1)):
        piv = Vector((X + 0.012, y0 + 0.22 if sgn < 0 else y1 - 0.22, S.FRONT_WIN_Z[0] + 0.07))
        ang = math.radians(118 if sgn < 0 else 62)
        tip = piv + Vector((0.0, math.cos(ang) * 0.62, math.sin(ang) * 0.62))
        parts.append(bl.cyl("wiper_pivot", coll, 0.022, 0.035, piv + Vector((0.005, 0, 0)), "X", 14, M["black_plastic"]))
        parts.append(bl.curve_mesh("wiper_arm", coll, [tuple(piv + Vector((0.02, 0, 0))),
                                                         tuple(tip + Vector((0.02, 0, 0)))], 0.008,
                                   M["black_plastic"], res=4))
        bd = (tip - piv).normalized()
        b0 = tip - bd * 0.45
        parts.append(bl.curve_mesh("wiper_blade", coll, [tuple(b0 + Vector((0.026, 0, 0))),
                                                           tuple(tip + Vector((0.026, 0, 0)))], 0.006,
                                   M["rubber"], res=4))
    # recessed hand-holds below the windows and foot-steps at the bottom of
    # the face: a dark pocket under a body-coloured overhanging lip with short
    # end returns (photos: 101-2, 101-7, 101-9)
    for (y0, y1) in S.FRONT_WIN:
        cy = (y0 + y1) / 2
        for z, w, h in ((1.86, 0.44, 0.05), (1.21, 0.46, 0.055)):
            parts.append(bl.box("handhold_pocket", coll, (0.012, w, h), (X - 0.002, cy, z), M["black_plastic"],
                                bevel=0.004))
            parts.append(bl.box("handhold_lip", coll, (0.024, w + 0.03, 0.014), (X + 0.010, cy, z + h / 2 + 0.004),
                                M["body"], bevel=0.005))
            for sy in (-1, 1):
                parts.append(bl.box("handhold_end", coll, (0.02, 0.014, h + 0.012),
                                    (X + 0.008, cy + sy * (w / 2 + 0.008), z + 0.003), M["body"], bevel=0.004))
    # skirt boxes (排障器 / front lower covers)
    for sgn in (-1, 1):
        ya, yb = S.SKIRT_Y
        y0, y1 = (ya, yb) if sgn > 0 else (-yb, -ya)
        sk = bl.box_minmax("Skirt", coll, (X - 0.40, y0, S.SKIRT_Z[0]), (X - 0.005, y1, S.SKIRT_Z[1]),
                           M["endbox"], bevel=0.015)
        parts.append(sk)
        # stiffening ribs / label plates
        parts.append(bl.box("skirt_rib", coll, (0.01, y1 - y0 - 0.06, 0.03), (X - 0.002, (y0 + y1) / 2, 0.52),
                            M["endbox"], bevel=0.003))
        parts.append(bl.box("inspection_plate", coll, (0.004, 0.16, 0.12), (X - 0.003, (y0 + y1) / 2 + 0.1 * sgn, 0.80),
                            M["label_white"], bevel=0.001))
    # centre lower panel between the skirts
    parts.append(bl.box_minmax("FrontUnderPanel", coll, (X - 0.45, -0.62, 0.86), (X - 0.12, 0.62, 0.95),
                               M["underbody_gray"], bevel=0.01))
    # coupler: draft gear, shank, head (tight-lock style), electric coupler
    parts.append(bl.box_minmax("DraftGear", coll, (X - 1.4, -0.2, 0.74), (X - 0.2, 0.2, 0.95), M["steel_dark"],
                               bevel=0.02))
    parts.append(bl.box_minmax("CouplerShank", coll, (X - 0.3, -0.09, 0.80), (X + 0.12, 0.09, 0.96), M["coupler"],
                               bevel=0.02))
    head = bl.box_minmax("CouplerHead", coll, (X + 0.08, -0.19, 0.72), (S.COUPLER_FACE - 0.03, 0.19, 1.04),
                         M["coupler"], bevel=0.025)
    parts.append(head)
    parts.append(bl.box_minmax("CouplerFace", coll, (S.COUPLER_FACE - 0.035, -0.17, 0.74), (S.COUPLER_FACE, 0.17, 1.02),
                               M["coupler"], bevel=0.01))
    # guide pin (+y) and funnel boss (-y)
    parts.append(bl.cyl("GuidePin", coll, 0.05, 0.10, (S.COUPLER_FACE + 0.04, 0.085, 0.88), "X", 16, M["coupler"],
                        r2=0.02))
    parts.append(bl.cyl("Funnel", coll, 0.065, 0.02, (S.COUPLER_FACE + 0.005, -0.085, 0.88), "X", 16,
                        M["black_plastic"]))
    parts.append(bl.box_minmax("ElecCoupler", coll, (X + 0.05, -0.17, 0.53), (S.COUPLER_FACE - 0.02, 0.17, 0.70),
                               M["coupler"], bevel=0.015))
    parts.append(bl.box_minmax("ElecCouplerCover", coll, (S.COUPLER_FACE - 0.025, -0.15, 0.55),
                               (S.COUPLER_FACE - 0.005, 0.15, 0.68), M["black_plastic"], bevel=0.006))
    parts.append(bl.box_minmax("ElecCouplerArm", coll, (X - 0.3, -0.05, 0.60), (X + 0.08, 0.05, 0.75),
                               M["steel_dark"], bevel=0.01))
    # air hoses either side of the coupler
    for y in (-0.32, 0.32):
        parts.append(bl.curve_mesh("AirHose", coll, [(X - 0.15, y, 0.86), (X + 0.05, y, 0.84),
                                                      (X + 0.12, y * 0.95, 0.70), (X + 0.10, y * 0.9, 0.58)],
                                   0.022, M["rubber"], bezier=True, res=8))
        parts.append(bl.cyl("AirCock", coll, 0.03, 0.06, (X - 0.15, y, 0.86), "X", 12, M["steel_dark"]))
    # small step plates (front access)
    for y in (-0.95, 0.95):
        parts.append(bl.box("FrontStep", coll, (0.20, 0.34, 0.012), (X - 0.30, y, 0.38), M["steel_dark"], bevel=0.003))
    return _both_ends(parts)


# ---------------------------------------------------------------------------
# side details
# ---------------------------------------------------------------------------

def side_details(coll, M):
    parts = []
    # crew-door grab handles (vertical, both sides of crew door), +Y side end B
    x0, x1, z0, z1, _ = S.SIDE_OPEN["crew_door"]
    for x in (x0 - 0.06, x1 + 0.06):
        y = S.W2
        parts.append(bl.curve_mesh("GrabHandle", coll, [(x, y - 0.005, 1.30), (x, y + 0.045, 1.33), (x, y + 0.045, 2.55),
                                                        (x, y - 0.005, 2.58)], 0.012, M["stainless"], res=6))
    # crew step under the crew door
    cx = (x0 + x1) / 2
    parts.append(bl.box("CrewStep", coll, (0.42, 0.20, 0.012), (cx, S.WB + 0.02, 0.62), M["steel_dark"], bevel=0.003))
    for x in (cx - 0.2, cx + 0.2):
        parts.append(bl.box("CrewStepHanger", coll, (0.025, 0.02, 0.34), (x, S.WB - 0.04, 0.79), M["steel_dark"]))
    # door control / chime units and door lamps beside the passenger doors
    for nm in ("door_b", "door_a"):
        x0, x1, z0, z1, _ = S.SIDE_OPEN[nm]
        lamp_x = x1 + 0.10 if nm == "door_b" else x0 - 0.10
        parts.append(side_plate("DoorLamp", coll, 1, bl.rrect(0.05, 0.05, 0.02, 3, lamp_x, 3.06), 0.0, 0.025, 0.0,
                                M["door_lamp"]))
        # outside door buttons (半自動 open/close) – small box with two buttons
        bx = x0 - 0.09 if nm == "door_b" else x1 + 0.09
        parts.append(side_plate("DoorButtonBox", coll, 1, bl.rrect(0.07, 0.16, 0.01, 2, bx, 1.80), 0.0, 0.018, 0.0,
                                M["black_plastic"]))
        for z in (1.84, 1.76):
            parts.append(side_plate("DoorButton", coll, 1, bl.rrect(0.035, 0.035, 0.015, 3, bx, z), 0.018, 0.026, 0.0,
                                    M["button_green"] if z > 1.8 else M["button_red"]))
    # side destination indicator (LED) ahead of the window block
    dx0, dx1 = S.WIN_X1 + 0.12, S.WIN_X1 + 0.50
    parts.append(side_plate("SideDestFrame", coll, 1, bl.rrect(dx1 - dx0, 0.20, 0.02, 3, (dx0 + dx1) / 2, 3.07), 0.0,
                            0.012, 0.0, M["black_plastic"]))
    parts.append(side_plate("SideDestLED", coll, 1, bl.rrect(dx1 - dx0 - 0.04, 0.15, 0.01, 3, (dx0 + dx1) / 2, 3.07),
                            0.012, 0.016, 0.0, M["dest_led_side"]))
    # cant-rail rain gutters (水切り): short L-section strips right under the
    # cant edge, only over the doorways near the body ends (photo 101-7: from
    # just short of the end corner back past door_b; it throws a dark shadow
    # line onto the side).  +Y side: over the crew door and door_b; the -Y
    # side (built here at end B, point-mirrored) has door_a and the small window.
    def gutter(x0, x1, y_sign):
        zt, zb = S.ZS - 0.004, S.ZS - 0.034
        lip, out = 0.006, 0.024
        sec = [(0.0, zb), (out, zb), (out, zt), (out - lip, zt), (out - lip, zb + 0.007), (0.0, zb + 0.007)]
        ob = bl.prism("RainGutter", coll, [(y, z) for y, z in sec], "YZ", x0, x1, M["body"])
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        for v in bm.verts:
            v.co.y = y_sign * (S.W2 - 0.004 + v.co.y)
        if y_sign < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
        bl.bevel_mod(ob, 0.0025, 2, 40)
        return ob

    parts.append(gutter(S.SIDE_OPEN["door_b"][0] - 0.12, S.XE - 0.27, +1))
    parts.append(gutter(-S.SIDE_OPEN["door_a"][1] - 0.05, S.XE - 0.27, -1))
    # drip strips above doors
    for nm in ("door_b", "door_a", "crew_door"):
        x0, x1, z0, z1, _ = S.SIDE_OPEN[nm]
        parts.append(side_plate("DoorDrip", coll, 1, bl.rrect(x1 - x0 + 0.12, 0.02, 0.0, 1, (x0 + x1) / 2, z1 + 0.06),
                                0.0, 0.018, 0.0, M["body"]))
    # mirror to the other side by point symmetry
    return _both_ends(parts)


# ---------------------------------------------------------------------------
# roof
# ---------------------------------------------------------------------------

def _roof_box(name, coll, x0, x1, y0, y1, h, mat, bevel=0.02, embed=0.05):
    zb = min(S.roof_z(y0), S.roof_z(y1)) - embed
    zt = max(S.roof_z(y0), S.roof_z(y1)) + h
    return bl.box_minmax(name, coll, (x0, y0, zb), (x1, y1, zt), mat, bevel=bevel)


def roof(coll, M):
    parts = []
    # --- main air conditioner (AU26J class, engine-driven system condenser/evap)
    x0, x1 = 3.30, 5.30
    ac = _roof_box("AC_Unit", coll, x0, x1, -0.88, 0.88, 0.26, M["roof_equip"], bevel=0.04)
    parts.append(ac)
    zt = max(S.roof_z(0.88), S.roof_z(0)) + 0.26
    lid = bl.box_minmax("AC_Lid", coll, (x0 + 0.18, -0.62, zt - 0.02), (x1 - 0.18, 0.62, zt + 0.07), M["roof_equip"],
                        bevel=0.025)
    parts.append(lid)
    # two service hatch outlines + louvre slots on the lid
    for cx in (x0 + 0.6, x1 - 0.6):
        parts.append(bl.box("AC_Hatch", coll, (0.55, 0.9, 0.012), (cx, 0.0, zt + 0.075), M["roof_equip"], bevel=0.005))
        for k in range(6):
            parts.append(bl.box("AC_Slot", coll, (0.30, 0.025, 0.006), (cx, -0.3 + k * 0.12, zt + 0.083),
                                M["black_plastic"]))
    # side louvres of the AC (both sides)
    for sgn in (-1, 1):
        for k in range(14):
            x = x0 + 0.15 + k * 0.122
            parts.append(bl.box("AC_Louvre", coll, (0.07, 0.012, 0.16), (x, sgn * 0.885, zt - 0.13), M["roof_equip_dark"],
                                rot=(0, 0, math.radians(20))))
    # small box in front of AC
    parts.append(_roof_box("RoofBox1", coll, 5.40, 5.90, 0.15, 0.85, 0.16, M["roof_equip"], bevel=0.03))
    # --- centre equipment box (radiator/condenser cover) with fan grilles
    cx0, cx1 = -1.60, 2.20
    rb = _roof_box("RoofCentreBox", coll, cx0, cx1, -0.62, 0.62, 0.20, M["roof_equip"], bevel=0.035)
    parts.append(rb)
    ztop = S.roof_z(0) + 0.20
    for fx in (cx0 + 0.95, cx1 - 0.95):
        parts.append(bl.cyl("FanRing", coll, 0.36, 0.04, (fx, 0.0, ztop + 0.01), "Z", 40, M["roof_equip"], bevel=0.008))
        parts.append(bl.cyl("FanWell", coll, 0.32, 0.03, (fx, 0.0, ztop + 0.02), "Z", 40, M["black_plastic"]))
        for k in range(7):  # grille bars
            parts.append(bl.box("FanBar", coll, (0.66, 0.012, 0.012), (fx, -0.27 + k * 0.09, ztop + 0.035), M["steel_dark"]))
        parts.append(bl.cyl("FanHub", coll, 0.07, 0.03, (fx, 0.0, ztop + 0.03), "Z", 16, M["steel_dark"]))
    for sgn in (-1, 1):
        for k in range(26):
            x = cx0 + 0.12 + k * 0.137
            parts.append(bl.box("CentreLouvre", coll, (0.08, 0.012, 0.11), (x, sgn * 0.625, S.roof_z(0.62) + 0.09),
                                M["roof_equip_dark"], rot=(0, 0, math.radians(15))))
    # --- exhaust stack (sooty) with base
    ex, ey = 2.65, 0.52
    zb = S.roof_z(ey)
    parts.append(bl.box("ExhaustBase", coll, (0.34, 0.30, 0.12), (ex, ey, zb + 0.03), M["roof_equip"], bevel=0.02))
    parts.append(bl.cyl("ExhaustPipe", coll, 0.075, 0.36, (ex, ey, zb + 0.24), "Z", 24, M["exhaust"]))
    parts.append(bl.cyl("ExhaustLip", coll, 0.085, 0.02, (ex, ey, zb + 0.42), "Z", 24, M["exhaust"]))
    parts.append(bl.cyl("ExhaustBore", coll, 0.06, 0.02, (ex, ey, zb + 0.425), "Z", 24, M["soot"]))
    # --- small box near each end + antennas + horn cover (built for end B)
    end_parts = []
    end_parts.append(_roof_box("RoofLowBox", coll, 6.60, 7.40, -0.65, 0.15, 0.10, M["roof_equip"], bevel=0.025))
    ax, ay = 7.45, -0.45
    za = S.roof_z(ay)
    end_parts.append(bl.box("AntennaBase", coll, (0.22, 0.16, 0.05), (ax, ay, za + 0.01), M["roof_equip"], bevel=0.01))
    end_parts.append(bl.cyl("RadioAntenna", coll, 0.055, 0.24, (ax, ay, za + 0.14), "Z", 20, M["antenna"], bevel=0.01))
    end_parts.append(bl.cyl("AntennaCap", coll, 0.06, 0.03, (ax, ay, za + 0.27), "Z", 20, M["antenna"], bevel=0.01))
    end_parts.append(bl.curve_mesh("AntennaCable", coll, [(ax - 0.1, ay, za + 0.02), (ax - 0.4, ay - 0.05, za + 0.01),
                                                          (ax - 0.8, ay - 0.05, S.roof_z(ay - 0.05) + 0.01)], 0.012,
                                   M["black_plastic"], bezier=True))
    gx, gy = 7.6, 0.25
    end_parts.append(bl.cyl("GPS_Antenna", coll, 0.05, 0.03, (gx, gy, S.roof_z(gy) + 0.01), "Z", 16, M["black_plastic"],
                            bevel=0.01))
    # roof walkway anti-slip patches near ends (maintenance steps)
    end_parts.append(_roof_box("RoofVent", coll, 7.85, 8.0, -0.25, 0.25, 0.04, M["roof_equip"], bevel=0.01, embed=0.03))
    parts += _both_ends(end_parts)
    # second (smaller) box at A side of centre box
    parts.append(_roof_box("RoofBox2", coll, -4.2, -3.2, -0.55, 0.35, 0.14, M["roof_equip"], bevel=0.03))
    return parts
