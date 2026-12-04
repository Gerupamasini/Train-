"""UVs of the E7 parts: painted faces (livery atlas) by projection onto
the reference skin (body.project_uv), the rest by box / fit mapping."""
from lib import uv as UV
from e7 import body as B

ATLAS_MATS = {"E7_Body"}
FIT_MATS = {"LED_Side", "Gauge", "Cab_Monitor"}


def assign(ob):
    names = {m.name.split(".")[0] for m in ob.data.materials if m}
    UV.assign(ob, 0.5, FIT_MATS, ATLAS_MATS)
    for mn in names & ATLAS_MATS:
        B.project_uv(ob, None, mn)
    return ob
