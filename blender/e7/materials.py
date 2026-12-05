"""PBR materials with procedural weathering (Cycles) for the E7 / W7.

Scene custom properties read by the shaders:
  scene["livery"]      0..n-1, paint scheme (livery.LIVERY_ORDER)
  scene["weathering"]  0 (fresh from the works) .. 1 (in service) .. 1.5
  scene["lights"]      0 off, 1 head lights, 2 tail lights
"""
from lib import bl
from lib.shading import NB, emission_image, glass, grime_material, livery_switch, scene_value, wheel_material
from lib.shading import new_material as _new
from e7 import livery as LV
from e7 import spec as S


def _weather(nb, base, gloss=0.16):
    """Weathering on a painted surface: brake dust and road grime on the
    lower body (strongest around the bogies), light rain streaks from the
    window corners, crevice dirt from AO, dust on the roof and insects on
    the nose.  Returns (colour, roughness) sockets."""
    wx = scene_value(nb, "weathering")
    pos = nb.n("ShaderNodeAttribute", attribute_name="wpos").outputs["Vector"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(pos, sep.inputs[0])
    x, y, z = sep.outputs
    # brake / wheel dust: brown-grey, around the four wheelsets
    near = None
    for xb in (S.BOGIE_X, -S.BOGIE_X):
        d = nb.math("ABSOLUTE", nb.math("SUBTRACT", x, xb))
        f = nb.maprange(d, 2.6, 1.2)
        near = f if near is None else nb.math("MAXIMUM", near, f)
    low = nb.math("POWER", nb.maprange(z, 1.55, 0.75), 1.4)
    n1 = nb.noise(pos, 1.6, 6.0, 0.62)
    low = nb.math("MULTIPLY", low, nb.math("MULTIPLY_ADD", n1, 0.9, 0.15))
    low = nb.math("MULTIPLY", low, nb.math("MULTIPLY_ADD", near, 0.75, 0.35))
    # rain streaks (stretched noise) below the window line
    mp = nb.n("ShaderNodeMapping", vector_type="POINT")
    mp.inputs["Scale"].default_value = (30.0, 30.0, 0.8)
    nb.ln(pos, mp.inputs["Vector"])
    streak = nb.maprange(nb.noise(mp.outputs[0], 1.0, 3.0, 0.5), 0.56, 0.74)
    streak = nb.math("MULTIPLY", streak, nb.maprange(z, 2.45, 2.15, 0.0, 0.6))
    ao = nb.n("ShaderNodeAmbientOcclusion", samples=8, inside=False, only_local=False)
    ao.inputs["Distance"].default_value = 0.12
    crev = nb.math("POWER", nb.math("SUBTRACT", 1.0, ao.outputs["AO"], clamp=True), 1.4)
    dirt = nb.math("ADD", nb.math("MULTIPLY", low, 0.65), nb.math("MULTIPLY", streak, 0.10))
    dirt = nb.math("ADD", dirt, nb.math("MULTIPLY", crev, 0.45), clamp=True)
    dirt = nb.math("MULTIPLY", dirt, wx)
    dcol = nb.mix(nb.noise(pos, 5.0, 2.0), (0.24, 0.20, 0.16), (0.36, 0.34, 0.31))
    col = nb.mix(dirt, base, dcol)
    # roof: fine grey dust and brownish catenary wear, only on up-facing skin
    geo = nb.n("ShaderNodeNewGeometry")
    nsep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(geo.outputs["Normal"], nsep.inputs[0])
    up = nb.math("MULTIPLY", nb.maprange(nsep.outputs[2], 0.80, 0.95), nb.maprange(z, 3.35, 3.55))
    roof = nb.math("MULTIPLY", up, nb.math("MULTIPLY_ADD", nb.noise(pos, 1.1, 5.0), 0.28, -0.02))
    roof = nb.math("MULTIPLY", roof, wx)
    col = nb.mix(roof, col, (0.30, 0.27, 0.24))
    # insects on the nose: dark specks on the forward-facing skin near the tip
    fwd = nb.math("MULTIPLY", nb.maprange(nsep.outputs[0], 0.25, 0.75), nb.maprange(x, 11.0, 13.0))
    spk = nb.maprange(nb.noise(pos, 160.0, 2.0, 0.5), 0.71, 0.75)
    bugs = nb.math("MULTIPLY", nb.math("MULTIPLY", fwd, spk), nb.math("MULTIPLY", wx, 0.6))
    col = nb.mix(bugs, col, (0.10, 0.08, 0.05))
    rough = nb.math("MULTIPLY_ADD", nb.math("ADD", dirt, roof), 0.55, gloss, clamp=True)
    return col, rough


def _paint_finish(nb, rough):
    nb.ln(rough, nb.bsdf.inputs["Roughness"])
    # the pigment layer reflects little: the sheen comes from the clear coat,
    # so the colour stays deep with crisp reflections (photos)
    nb.bsdf.inputs["Specular IOR Level"].default_value = 0.22
    nb.bsdf.inputs["Coat Weight"].default_value = 0.45         # glossy clear coat
    nb.bsdf.inputs["Coat Roughness"].default_value = 0.06
    pos = nb.n("ShaderNodeAttribute", attribute_name="wpos").outputs["Vector"]
    bump = nb.n("ShaderNodeBump", in_Strength=0.02, in_Distance=0.0006)   # orange peel
    nb.ln(nb.noise(pos, 220.0, 2.0), bump.inputs["Height"])
    nb.ln(bump.outputs["Normal"], nb.bsdf.inputs["Normal"])
    nb.ln(bump.outputs["Normal"], nb.bsdf.inputs["Coat Normal"])


def body_material(tex, name="E7_Body"):
    """Livery atlas (switch by scene["livery"]) + weathering."""
    m = _new(name)
    nb = NB(m)
    uv = nb.n("ShaderNodeUVMap", uv_map="UVMap")
    imgs = [nb.image(tex["liveries"][k], uv.outputs["UV"]).outputs["Color"] for k in LV.LIVERY_ORDER]
    col, rough = _weather(nb, livery_switch(nb, imgs))
    nb.ln(col, nb.bsdf.inputs["Base Color"])
    _paint_finish(nb, rough)
    m["weathered"] = True
    return m


def paint_material(name, srgb, gloss=0.18):
    """Flat body-colour paint with the same weathering (skirts, covers)."""
    m = _new(name)
    nb = NB(m)
    col, rough = _weather(nb, tuple(bl.srgb_to_lin(srgb)), gloss)
    nb.ln(col, nb.bsdf.inputs["Base Color"])
    _paint_finish(nb, rough)
    m["weathered"] = True
    return m


def lamp_material(name, color, strength, mode, base=None):
    """Emissive lamp lit when scene["lights"] == mode (`base`: its colour
    when off, default the light colour)."""
    m = bl.principled(name, base or color, 0.25)
    nb = NB(m)
    on = nb.math("COMPARE", scene_value(nb, "lights"), float(mode), 0.5)
    nb.bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    nb.ln(nb.math("MULTIPLY", on, strength), nb.bsdf.inputs["Emission Strength"])
    m["exp_emit"] = list(color)
    m["exp_base"] = list(base or color)
    return m


def build(tex):
    P = bl.principled
    M = {}
    M["body"] = body_material(tex)
    M["skirt"] = paint_material("E7_Skirt", LV.SKIRT)
    M["under_paint"] = paint_material("E7_Underside", LV.UNDER, 0.35)
    M["inner"] = P("Body_Inner", (0.80, 0.79, 0.76), 0.5)   # interior wall panels
    M["glass_side"] = glass("Glass_Side", (0.30, 0.34, 0.36), 0.02)
    M["glass_front"] = glass("Glass_Front", (0.20, 0.30, 0.30), 0.01)   # green tint: the cab reads dark teal (photos)
    M["glass_door"] = glass("Glass_Door", (0.34, 0.38, 0.40), 0.02)
    M["rubber"] = P("Rubber", (0.018, 0.018, 0.018), 0.7)
    M["black_plastic"] = P("Black_Plastic", (0.02, 0.02, 0.022), 0.45)
    M["gasket"] = P("Window_Frame", (0.025, 0.026, 0.028), 0.35)
    M["chrome"] = P("Chrome", (0.90, 0.90, 0.90), 0.06, 1.0)
    M["stainless"] = P("Stainless", (0.62, 0.63, 0.64), 0.30, 1.0)
    M["alu"] = P("Aluminium", (0.70, 0.71, 0.72), 0.35, 1.0)
    M["reflector"] = P("Lamp_Reflector", (0.95, 0.95, 0.95), 0.04, 1.0)
    M["headlight_lens"] = glass("Headlight_Lens", (0.96, 0.96, 0.94), 0.02)
    M["headlight_emit"] = lamp_material("Headlight_LED", (1.0, 0.97, 0.90), 60.0, 1)
    M["taillight"] = lamp_material("TailLight_LED", (1.0, 0.03, 0.02), 30.0, 2, base=(0.12, 0.02, 0.02))
    M["housing"] = P("Lamp_Housing", (0.30, 0.31, 0.32), 0.25, 0.9)    # silver lamp chamber (photos)
    M["dest_led_side"] = emission_image("LED_Side", tex["led_side"], 3.0)
    M["underbody"] = grime_material("Underbody", tex["t_underbody"], rough=0.7, ao_dirt=0.6)
    M["underbody_gray"] = grime_material("Underbody_Grey", tex["t_grey"], rough=0.6, ao_dirt=0.6)
    M["coupler"] = grime_material("Coupler", tex["t_underbody"], rough=0.55, metal=0.4)
    M["gangway_bellows"] = grime_material("Bellows_Rubber", tex["t_underbody"], rough=0.85, ao_dirt=0.8,
                                          tint=(0.45, 0.45, 0.47), bump=0.3)
    M["label_white"] = P("Label_White", (0.8, 0.8, 0.78), 0.5)
    # bogies (hsr_bogie roles)
    M["bogie_frame"] = grime_material("Bogie_Frame", tex["t_bogie"], rough=0.65, ao_dirt=0.7)
    M["bogie"] = grime_material("Bogie_Dark", tex["t_underbody"], rough=0.7, ao_dirt=0.6)
    M["wheel"] = wheel_material((0.415, 0.432))
    M["axle"] = P("Axle", (0.25, 0.22, 0.2), 0.5, 0.8)
    M["brake_disc"] = grime_material("Brake_Disc", tex["t_grey"], rough=0.35, metal=0.9, tint=(0.95, 0.93, 0.9))
    M["damper"] = grime_material("Damper", tex["t_grey"], rough=0.45, metal=0.2, tint=(1.05, 1.07, 1.08))
    M["spring"] = grime_material("Spring", tex["t_underbody"], rough=0.6, metal=0.3)
    M["steel_dark"] = grime_material("Steel_Dark", tex["t_underbody"], rough=0.55, metal=0.5, tint=(0.7, 0.7, 0.7))
    M["brake_shoe"] = P("Brake_Pad", (0.18, 0.12, 0.08), 0.85, 0.3)
    M["gearbox"] = grime_material("Gearbox", tex["t_underbody"], rough=0.6, metal=0.2)
    M["pipe"] = P("Pipe", (0.10, 0.08, 0.06), 0.6, 0.5)
    M["conduit"] = P("Conduit", (0.05, 0.05, 0.05), 0.7)
    M["yellow"] = P("Yellow", (0.85, 0.62, 0.02), 0.5)
    M["coupling"] = P("Coupling_Cover", (0.80, 0.80, 0.78), 0.45)
    # interior
    M["floor"] = grime_material("Carpet", tex["t_carpet"], rough=0.9, ao_dirt=0.4, dirt_col=(0.2, 0.2, 0.2), bump=0.25)
    M["floor_vest"] = P("Vestibule_Floor", (0.30, 0.30, 0.31), 0.55)
    M["moquette"] = grime_material("Seat_Moquette", tex["t_moquette"], rough=0.95, ao_dirt=0.3,
                                   dirt_col=(0.05, 0.06, 0.12), bump=0.3)
    M["seat_shell"] = P("Seat_Shell", (0.52, 0.53, 0.54), 0.35, 0.0)
    M["seat_cover"] = P("Headrest_Cover", (0.86, 0.86, 0.84), 0.85)
    M["seat_base"] = P("Seat_Base", (0.20, 0.20, 0.21), 0.4, 0.5)
    M["armrest"] = P("Armrest", (0.12, 0.12, 0.13), 0.45)
    M["wood"] = grime_material("Wood_Panel", tex["t_wood"], rough=0.45, ao_dirt=0.2, bump=0.05)
    M["partition"] = P("Partition", (0.85, 0.84, 0.80), 0.45)
    M["ceiling"] = P("Ceiling", (0.93, 0.93, 0.91), 0.45)
    M["rack"] = P("Luggage_Rack", (0.62, 0.63, 0.64), 0.32, 0.9)
    M["light_cover"] = P("Light_Cover", (0.95, 0.95, 0.95), 0.3, emission=(1.0, 0.97, 0.92), emission_strength=12.0)
    M["interior_light"] = P("Interior_Light", (1, 1, 1), 0.3, emission=(1.0, 0.95, 0.86), emission_strength=6.0)
    M["cab_desk"] = P("Cab_Desk", (0.18, 0.19, 0.21), 0.5)
    M["cab_panel"] = P("Cab_Panel", (0.55, 0.56, 0.57), 0.5)
    M["instrument"] = P("Instrument_Panel", (0.04, 0.045, 0.05), 0.4)
    M["gauge"] = emission_image("Gauge", tex["gauge"], 0.3)
    M["monitor"] = emission_image("Cab_Monitor", tex["monitor"], 1.5)
    M["cab_seat"] = P("Cab_Seat", (0.06, 0.08, 0.14), 0.8)
    M["button_green"] = P("Button_Green", (0.05, 0.4, 0.1), 0.3)
    M["button_red"] = P("Button_Red", (0.5, 0.03, 0.03), 0.3)
    return M
