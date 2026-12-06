"""空中戦艦「富士」（『紺碧の艦隊』小説表紙のカットアウェイ図の版）– layout.

The Fuji of the novels is "two Type 2 flying boats joined together" (原作では
二式大艇 2 機を連結した形状).  This build follows the cutaway drawing on a
cover of the novels (white lines on black): two H8K2 hulls side by side,
joined by a deep centre wing; three turboprops on each outer wing (the cutaway leaves one of the
near-side nacelles off to show the wing tanks); a swept, square-tipped fin on
each hull with one tailplane bridging the two; a rounded nose with a small
gun position instead of the glazed bow cap; no wing-tip floats.

Everything else is the H8K2 of blender/h8k2 (hull lines, cockpit canopy,
windows, turrets, spray strakes, wing sections), imported unchanged.  All
tables are in the aircraft frame of h8k2/geom.py:
  s = station from the nose (m, aft +), y = lateral (m, + port), z = height
  above the forebody keel at the main step (m).
"""
import spec as S              # H8K2 dimensions (blender/h8k2/spec.py)

# ---------------------------------------------------------------------------
# general arrangement.  A pinhole camera fitted to the cover drawing on the
# two noses, the fin tips and the tail cones (rms 4 px) puts the hull centre
# lines ~7.9 m apart.  (The painting's perspective is not consistent across
# the wings, so the span is not taken from it: each outer wing is the H8K2
# wing half.)
# ---------------------------------------------------------------------------
HULL_Y = 4.0                                  # hull centre lines at y = +-HULL_Y
HULLS = (("P", +1), ("S", -1))                # port hull (+y), starboard hull (-y)
SPAN = 2 * (HULL_Y + S.WING_TIP_B)            # 46.00 m
LENGTH = S.TAIL_TURRET["s1"] - S.BOW_TURRET["s_front"]   # 28.13 m (H8K2 hull)

# centre wing: the H8K2 root section (b = 0, 21 % thick) carried straight
# across between the hull centre lines; the outer wings are the H8K2 wing
# halves from each hull's centre line out (b = 0 .. 19 m)
CENTRE_STATIONS = 25
CENTRE_OVERLAP = 0.30        # centre wing runs this far past each hull centre line (inside the hull)

# ---------------------------------------------------------------------------
# turboprops (一石発動機, "turboprop Walter engines" of the novel), three per
# outer wing; b = span station from the hull centre line, outboard
# ---------------------------------------------------------------------------
ENGINE_B = (("Inner", 3.30), ("Middle", 7.30), ("Outer", 11.30))
NACELLE_R = 0.60            # nacelle radius
LIP_R = 0.50                # outer radius at the intake lip
INTAKE_R = 0.44             # annular intake round the spinner
SPINNER_L = 1.00            # pointed spinner, tip to base
SPINNER_R = 0.40
PROP_D = 3.60               # four-blade propeller
PROP_X = 0.68               # blade axis behind the spinner tip
NOSE_AHEAD = 3.10           # spinner tip this far ahead of the wing leading edge
COWL_LEN = 1.80             # lip to the first panel joint (intake cowl)
TUB_END = 0.70              # lower nacelle ends at this chord fraction (ahead of the flaps)
TOP_FAIR = 3.00             # upper nacelle fairs into the wing top over this length
NOZZLE_R = 0.21             # jet pipe at the rear of the nacelle


def engines():
    out = []
    for name, b in ENGINE_B:
        z = S.wing_chord_plane(b) + 0.10
        le = S.WING_LE(b)
        out.append(dict(name=name, b=b, z=z, le=le, te=S.WING_TE(b),
                        s_tip=le - NOSE_AHEAD))
    return out


ENGINES = engines()

# ---------------------------------------------------------------------------
# tail: a fin on each hull (straight swept leading edge, near-vertical
# trailing edge, square tip with rounded corners), one tailplane between them
# ---------------------------------------------------------------------------
FIN = dict(z0=4.55, z_top=8.95,
           le_root=22.55, le_sweep=0.70,      # ds/dz of the leading edge
           te_root=27.55, te_sweep=-0.04,
           corner=0.30,                       # radius of the rounded tip corners
           tc_root=0.11, tc_top=0.085,
           hinge=26.32, rudder_z0=5.30)       # vertical rudder hinge


def fin_le(z):
    return FIN["le_root"] + FIN["le_sweep"] * (z - FIN["z0"])


def fin_te(z):
    return FIN["te_root"] + FIN["te_sweep"] * (z - FIN["z0"])


TAILPLANE = dict(z=4.84, s_le=24.45, s_te=27.35, hinge=26.38, tc=0.10,
                 elev_y=HULL_Y - 0.62)        # elevator between the fin-root fairings

# aerial from the aft dorsal mast to the fin leading edge (see airframe.masts)
AERIAL_FIN_Z = 8.20

# ---------------------------------------------------------------------------
# nose: the H8K2 bow cap skinned over (opaque), with a small glazed gun
# position at the front (cover: a ring with a barrel at the tip of each nose)
# ---------------------------------------------------------------------------
NOSE_GUN = dict(r=0.21, ds=0.05)              # ball radius, set back from the cap front
# rounder than the H8K2 glazed cap (plan_n 3.0, prof_n 1.6): elliptic plan
# sections and a fuller side profile, for the cap and the chin shelf under it
NOSE_CAP = dict(plan_n=2.0, prof_n=2.4)

# ---------------------------------------------------------------------------
# markings: same colours as the H8K2 (濃緑色 / 明灰白色).  Hinomaru on the
# outboard side of each hull and near the wing tips (cover: discs near both
# tips); yellow IFF strip on the inner leading edge of the outer wings.
# ---------------------------------------------------------------------------
HINOMARU_HULL = S.HINOMARU_HULL
HINOMARU_WING = dict(b=15.4, chord_frac=0.45, r=1.0)
IFF_SPAN = (1.45, 9.4)
