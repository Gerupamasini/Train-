"""Front-end, side and roof parts of KiHa 101, placed from the reusable
builders in lib.parts.  End-B parts get a point-symmetric copy at end A."""
from lib import parts
from lib.parts import front as F
from lib.parts import roof as R
from lib.parts import side as SD
from kiha101 import livery as LV
from kiha101 import spec as S
from kiha101.car import livery_only, swap_material

at = parts.at


# ---------------------------------------------------------------------------
# front end
# ---------------------------------------------------------------------------

def front_end(car):
    M, C = car.M, car.coll("front")
    X = S.XE                 # face of the window panels
    XB = S.XE + S.BAND_D     # face of the raised centre band (gangway, headlights)

    # gangway frame (幌枠): flat stainless frame with bellows bolts
    hw, z0, z1 = S.GANG_OUT
    iw, iz0, iz1 = S.GANG_IN
    car.ends("GangwayFrame", F.gangway_frame(C, M, 2 * hw, z1 - z0, 2 * iw, iz1 - iz0, iz0 - z0), "front",
             at((XB, 0, z0)))

    # headlights: stainless bezel with two rectangular sealed beams (photo
    # 101-2, 2019).  End B leads (lamps lit), end A trails (lamps dark).
    bw, hz0, hz1 = S.HEADLIGHT
    ly, lw, lh = S.HEADLIGHT_LAMP
    _, ha = car.ends("Headlights", F.headlight_pair(C, M, 2 * bw, hz1 - hz0, ly, lw, lh), "front",
                     at((XB, 0, (hz0 + hz1) / 2)), linked=False)
    swap_material(ha, M["headlight_emit"], M["headlight_off"])

    # tail lights behind the glass in the outer top corners of both front
    # windows (lit at the trailing end A), destination LED in the +Y window
    wz1 = S.FRONT_WIN_Z[1]
    xl = X - 0.083
    (y0, _), (_, y1) = S.FRONT_WIN
    tr = car.part("TailLight_R_B", F.tail_light(C, M), "front", at((xl, y0 + 0.13, wz1 - 0.13)), kind="TailLight",
                  end="B")
    car.copy(tr, "TailLight_L_B", at((xl, y1 - 0.13, wz1 - 0.13)), end="B")
    ta = car.copy(tr, "TailLight_L_A", parts.point_sym(tr.matrix_world), linked=False, end="A")
    swap_material(ta, M["taillight"], M["taillight_on"])
    car.copy(ta, "TailLight_R_A", parts.point_sym(at((xl, y1 - 0.13, wz1 - 0.13))), end="A")
    car.ends("DestLED", F.dest_led(C, M), "front", at((xl, S.FRONT_WIN[1][0] + 0.32, wz1 - 0.12)))

    # wipers (parked), one mesh for all four
    zp = S.FRONT_WIN_Z[0] + 0.07
    wr = at((X + 0.012, y0 + 0.22, zp), rot=(118, 0, 0))
    wl = at((X + 0.012, y1 - 0.22, zp), rot=(62, 0, 0))
    w = car.part("Wiper_R_B", F.wiper(C, M), "front", wr, kind="Wiper", end="B")
    car.copy(w, "Wiper_L_B", wl, end="B")
    car.copy(w, "Wiper_L_A", parts.point_sym(wr), end="A")
    car.copy(w, "Wiper_R_A", parts.point_sym(wl), end="A")

    # recessed hand-holds under the windows and foot-steps lower down
    # (photos 101-2, 101-7, 101-9).  Their lips are painted, so every
    # position has its own mesh (UVs on the livery) and only the end-A copy
    # shares it.
    for (wy0, wy1), lr in zip(S.FRONT_WIN, "RL"):
        cy = (wy0 + wy1) / 2
        for kind, z, ww, hh in (("HandHold", 1.86, 0.44, 0.05), ("FootHold", 1.21, 0.46, 0.055)):
            car.ends(f"{kind}_{lr}", F.handhold(C, M, ww, hh), "front", at((X, cy, z)), kind=kind)

    # skirts (lower front covers), lower panel, steps
    ya, yb = S.SKIRT_Y
    for sgn, lr in ((1, "L"), (-1, "R")):
        yc = sgn * (ya + yb) / 2
        car.ends(f"Skirt_{lr}", F.skirt(C, M, yb - ya, S.SKIRT_Z[1] - S.SKIRT_Z[0], plate_y=0.1 * sgn), "front",
                 at((X, yc, S.SKIRT_Z[1])), kind="Skirt")
    car.ends("FrontUnderPanel", F.under_panel(C, M), "front", at((X, 0, 0.95)))

    # bolted reinforcing plates on the lower front corners: a KiHa 100-0
    # retrofit (photo 100-46), so shown only with the KiHa 100 standard
    # livery (scene property 'livery')
    yo, w, pz0, pz1, t = S.K100_PLATE
    for sgn, lr in ((1, "L"), (-1, "R")):
        for ob in car.ends(f"FrontCornerPlate_{lr}", F.corner_plate(C, M, w, pz1 - pz0, t, sgn), "front",
                           at((X, sgn * (yo - w / 2), (pz0 + pz1) / 2)), kind=f"FrontCornerPlate_{lr}",
                           description="KiHa 100-0 lower front corner reinforcing plate"):
            livery_only(ob, ["kiha100"], LV.LIVERY_ORDER)
    st = car.part("FrontStep_R_B", F.step_plate(C, M), "front", at((X - 0.30, -0.95, 0.38)), kind="FrontStep", end="B")
    car.copy(st, "FrontStep_L_B", at((X - 0.30, 0.95, 0.38)), end="B")
    car.copy(st, "FrontStep_L_A", at((-X + 0.30, 0.95, 0.38)), end="A")
    car.copy(st, "FrontStep_R_A", at((-X + 0.30, -0.95, 0.38)), end="A")

    # couplers and brake hoses
    reach = S.COUPLER_FACE - X
    car.ends("Coupler", F.tightlock_coupler(C, M, reach), "front", at((X, 0, S.COUPLER_Z)))
    car.ends("ElectricCoupler", F.electric_coupler(C, M, reach), "front", at((X, 0, S.COUPLER_Z)))
    for y, lr in ((0.32, "L"), (-0.32, "R")):
        car.ends(f"AirHose_{lr}", F.air_hose(C, M, 1.0 if y > 0 else -1.0), "front", at((X - 0.15, y, 0.86)),
                 kind="AirHose")


# ---------------------------------------------------------------------------
# side details (built on the +Y side, point-mirrored to the -Y side)
# ---------------------------------------------------------------------------

def side_details(car):
    M, C = car.M, car.coll("side")
    W2 = S.W2
    # crew-door grab handles and step
    x0, x1, *_ = S.SIDE_OPEN["crew_door"]
    g = car.part("GrabHandle_Crew1_L", SD.grab_handle(C, M), "side", at((x0 - 0.06, W2, 1.30)), kind="GrabHandle")
    car.copy(g, "GrabHandle_Crew1_R", parts.point_sym(g.matrix_world))
    g2 = car.copy(g, "GrabHandle_Crew2_L", at((x1 + 0.06, W2, 1.30)))
    car.copy(g, "GrabHandle_Crew2_R", parts.point_sym(g2.matrix_world))
    car.sides("CrewStep", SD.crew_step(C, M), "side", at(((x0 + x1) / 2, S.WB, 0.62)))

    # door lamps and outside door buttons beside the passenger doors
    lamp = btn = None
    for nm in ("door_b", "door_a"):
        x0, x1, *_ = S.SIDE_OPEN[nm]
        ml = at((x1 + 0.10 if nm == "door_b" else x0 - 0.10, W2, 3.06))
        mb = at((x0 - 0.09 if nm == "door_b" else x1 + 0.09, W2, 1.80))
        tag = nm.split("_")[1].upper()
        if lamp is None:
            lamp = car.part(f"DoorLamp_{tag}_L", SD.door_lamp(C, M), "side", ml, kind="DoorLamp")
            btn = car.part(f"DoorButtons_{tag}_L", SD.door_buttons(C, M), "side", mb, kind="DoorButtons")
        else:
            car.copy(lamp, f"DoorLamp_{tag}_L", ml)
            car.copy(btn, f"DoorButtons_{tag}_L", mb)
        car.copy(lamp, f"DoorLamp_{tag}_R", parts.point_sym(ml))
        car.copy(btn, f"DoorButtons_{tag}_R", parts.point_sym(mb))

    # side destination indicator ahead of the window block
    dx0, dx1 = S.WIN_X1 + 0.12, S.WIN_X1 + 0.50
    car.sides("SideDest", SD.side_dest(C, M, dx1 - dx0), "side", at(((dx0 + dx1) / 2, W2, 3.07)))

    # cant-rail rain gutters (水切り): short strips right under the cant edge,
    # only over the doorways near the body ends (photo 101-7).  Painted:
    # each length is its own mesh.
    # the car end of each turns up the side (photo 100-46)
    ga, gb = S.SIDE_OPEN["door_b"][0] - 0.12, S.XE - 0.27
    car.ends("RainGutter_L", SD.rain_gutter(C, M, gb - ga, hook=1), "side", at(((ga + gb) / 2, W2, S.ZS)),
             kind="RainGutter")
    ga = -S.SIDE_OPEN["door_a"][1] - 0.05
    car.ends("RainGutter_R", SD.rain_gutter(C, M, gb - ga, hook=-1), "side", at(((ga + gb) / 2, -W2, S.ZS), 180),
             kind="RainGutter")

    # drip strips over the doors
    for nm in ("door_b", "door_a", "crew_door"):
        x0, x1, z0, z1, _ = S.SIDE_OPEN[nm]
        car.sides(f"DoorDrip_{nm}", SD.door_drip(C, M, x1 - x0 + 0.12), "side", at(((x0 + x1) / 2, W2, z1 + 0.06)),
                  kind="DoorDrip")


# ---------------------------------------------------------------------------
# roof
# ---------------------------------------------------------------------------

def roof_mount(x0, x1, y0, y1):
    """Origin (on the highest roof point under the footprint) and the camber
    drop across it."""
    ys = [y0, y1] + ([0.0] if y0 < 0.0 < y1 else [])
    top = max(S.roof_z(y) for y in ys)
    low = min(S.roof_z(y) for y in (y0, y1))
    return at(((x0 + x1) / 2, (y0 + y1) / 2, top)), top - low


def roof(car):
    M, C = car.M, car.coll("roof")

    def box(name, x0, x1, y0, y1, h, bevel, embed=0.05, both=False):
        m, drop = roof_mount(x0, x1, y0, y1)
        pc = R.roof_box(C, M, x1 - x0, y1 - y0, h, drop, embed, bevel, name=name)
        if both:
            return car.ends(name, pc, "roof", m)
        return car.part(name, pc, "roof", m)

    # packaged air conditioner (AU26J class)
    m, drop = roof_mount(3.30, 5.30, -0.88, 0.88)
    car.part("AC_Unit", R.ac_unit(C, M, 2.0, 1.76, 0.26, drop), "roof", m)
    box("RoofBox1", 5.40, 5.90, 0.15, 0.85, 0.16, 0.03)
    # radiator / condenser cover with two fans
    m, drop = roof_mount(-1.60, 2.20, -0.62, 0.62)
    car.part("FanBox", R.fan_box(C, M, 3.8, 1.24, 0.20, drop, drop), "roof", m)
    # engine exhaust
    car.part("ExhaustStack", R.exhaust_stack(C, M), "roof", at((2.65, 0.52, S.roof_z(0.52))))
    box("RoofBox2", -4.2, -3.2, -0.55, 0.35, 0.14, 0.03)
    # near each end: low box, train-radio antenna, GPS puck, vent
    box("RoofLowBox", 6.60, 7.40, -0.65, 0.15, 0.10, 0.025, both=True)
    car.ends("RadioAntenna", R.radio_antenna(C, M), "roof", at((7.45, -0.45, S.roof_z(-0.45))))
    car.ends("GPS_Antenna", R.gps_antenna(C, M), "roof", at((7.6, 0.25, S.roof_z(0.25))))
    box("RoofVent", 7.85, 8.0, -0.25, 0.25, 0.04, 0.01, embed=0.03, both=True)
