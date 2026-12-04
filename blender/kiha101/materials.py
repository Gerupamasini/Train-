"""PBR materials with procedural weathering (Cycles) for KiHa 101."""
import bpy

from lib import bl
from kiha101 import livery as LV


class NB:
    """Tiny node-building helper."""

    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.N = self.nt.nodes
        self.L = self.nt.links
        self.bsdf = self.N.get("Principled BSDF")
        self.out = self.N.get("Material Output")

    def n(self, kind, **kw):
        nd = self.N.new(kind)
        for k, v in kw.items():
            if k.startswith("in_"):
                nd.inputs[k[3:].replace("_", " ")].default_value = v
            else:
                setattr(nd, k, v)
        return nd

    def ln(self, a, b):
        self.L.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                self.ln(v, m.inputs[i])
        return m.outputs[0]

    def maprange(self, v, a, b, c=0.0, d=1.0):
        m = self.n("ShaderNodeMapRange", clamp=True)
        self.ln(v, m.inputs["Value"])
        m.inputs["From Min"].default_value = a
        m.inputs["From Max"].default_value = b
        m.inputs["To Min"].default_value = c
        m.inputs["To Max"].default_value = d
        return m.outputs[0]

    def mix(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type="MIX", clamp_factor=True)
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v[:3], 1.0)
            else:
                self.ln(v, sock)
        return m.outputs[2]

    def noise(self, vec, scale, detail=4.0, rough=0.55):
        t = self.n("ShaderNodeTexNoise", in_Scale=scale, in_Detail=detail, in_Roughness=rough)
        self.ln(vec, t.inputs["Vector"])
        return t.outputs["Fac"]

    def image(self, path, vec=None, cs="sRGB", interp="Linear"):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = cs
        t = self.n("ShaderNodeTexImage", image=img, interpolation=interp)
        if vec is not None:
            self.ln(vec, t.inputs["Vector"])
        return t


def _new(name):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    return bpy.data.materials.new(name)


def scene_value(nb, prop):
    """Socket reading a scene custom property (scene["livery"], ...)."""
    a = nb.n("ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name=prop)
    return a.outputs["Fac"]


def livery_switch(nb, options):
    """Pick one of `options` (colour tuples or sockets) by scene["livery"]."""
    sel = scene_value(nb, "livery")
    out = options[0]
    for i, opt in enumerate(options[1:], start=1):
        fac = nb.math("COMPARE", sel, float(i), 0.5)
        out = nb.mix(fac, out, opt)
    return out


def body_material(tex, name="KiHa101_Body"):
    """Livery atlas + weathering (lower grime, streaks, AO dirt, roof soot).

    scene["livery"] (0..n-1) selects the paint scheme, scene["weathering"]
    (0..1) scales all dirt.
    """
    m = _new(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    uv = nb.n("ShaderNodeUVMap", uv_map="UVMap")
    imgs = [nb.image(tex["liveries"][k], uv.outputs["UV"]).outputs["Color"] for k in LV.LIVERY_ORDER]
    wx = scene_value(nb, "weathering")

    class _Liv:  # keeps the old `liv.outputs["Color"]` usage below working
        outputs = {"Color": livery_switch(nb, imgs)}
    liv = _Liv()
    # car-space position stored per vertex at build time ("wpos"), so the
    # weathering stays put when parts (doors) get their own pivots
    attr = nb.n("ShaderNodeAttribute", attribute_name="wpos")
    pos = attr.outputs["Vector"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(pos, sep.inputs[0])
    x, y, z = sep.outputs
    # lower body grime
    low = nb.math("POWER", nb.maprange(z, 1.75, 0.95), 1.6)
    n1 = nb.noise(pos, 2.2, 6.0, 0.6)
    low = nb.math("MULTIPLY", low, nb.math("MULTIPLY_ADD", n1, 0.9, 0.25))
    # vertical rain streaks (stretched noise), stronger under windows and at body ends
    mp = nb.n("ShaderNodeMapping", vector_type="POINT")
    mp.inputs["Scale"].default_value = (22.0, 22.0, 0.9)
    nb.ln(pos, mp.inputs["Vector"])
    st = nb.noise(mp.outputs[0], 1.0, 3.0, 0.5)
    streak = nb.maprange(st, 0.52, 0.72)
    zone = nb.math("MAXIMUM", nb.maprange(z, 2.05, 1.85, 0.25, 0.9), 0.25)
    streak = nb.math("MULTIPLY", streak, zone)
    # crevice dirt from ambient occlusion
    ao = nb.n("ShaderNodeAmbientOcclusion", samples=8, inside=False, only_local=False)
    ao.inputs["Distance"].default_value = 0.20
    crev = nb.math("POWER", nb.math("SUBTRACT", 1.0, ao.outputs["AO"], clamp=True), 1.3)
    dirt = nb.math("ADD", nb.math("MULTIPLY", low, 0.55), nb.math("MULTIPLY", streak, 0.22))
    dirt = nb.math("ADD", dirt, nb.math("MULTIPLY", crev, 0.55), clamp=True)
    dirt = nb.math("MULTIPLY", dirt, wx)
    # dirt colour varies between brownish road dust and grey grime
    dcol = nb.mix(nb.noise(pos, 6.0, 2.0), (0.30, 0.27, 0.22), (0.40, 0.39, 0.36))
    col = nb.mix(dirt, liv.outputs["Color"], dcol)
    # roof: patchy grey dirt + diesel soot around/behind the exhaust.  Only on
    # the roof proper (facing up, above the shoulder): the side facet and the
    # cant stay clean (photo 100-46)
    geo = nb.n("ShaderNodeNewGeometry")
    nsep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(geo.outputs["Normal"], nsep.inputs[0])
    up = nb.math("MULTIPLY", nb.maprange(nsep.outputs[2], 0.72, 0.90), nb.maprange(z, 3.40, 3.52))
    roof = nb.math("MULTIPLY", up, nb.math("MULTIPLY_ADD", nb.noise(pos, 1.3, 5.0), 0.7, 0.15))
    roof = nb.math("MULTIPLY", roof, wx)
    col = nb.mix(roof, col, (0.30, 0.29, 0.28))
    dx = nb.math("SUBTRACT", x, 2.65)
    dy = nb.math("SUBTRACT", y, 0.52)
    d2 = nb.math("ADD", nb.math("MULTIPLY", nb.math("MULTIPLY", dx, dx), 0.10),
                 nb.math("MULTIPLY", nb.math("MULTIPLY", dy, dy), 1.6))
    soot = nb.math("MULTIPLY", nb.math("EXPONENT", nb.math("MULTIPLY", d2, -1.0)), nb.maprange(z, 3.1, 3.4))
    soot = nb.math("MULTIPLY", soot, nb.math("MULTIPLY_ADD", nb.noise(pos, 4.0, 4.0), 0.8, 0.5), clamp=True)
    soot = nb.math("MULTIPLY", soot, wx)
    col = nb.mix(soot, col, (0.035, 0.033, 0.03))
    nb.ln(col, nb.bsdf.inputs["Base Color"])
    rough = nb.math("MULTIPLY_ADD", nb.math("ADD", dirt, nb.math("MULTIPLY", roof, 0.6)), 0.45, 0.28, clamp=True)
    rough = nb.math("ADD", rough, nb.math("MULTIPLY", soot, 0.3), clamp=True)
    nb.ln(rough, nb.bsdf.inputs["Roughness"])
    nb.bsdf.inputs["Coat Weight"].default_value = 0.12
    nb.bsdf.inputs["Coat Roughness"].default_value = 0.2
    # micro surface (orange peel) bump
    bump = nb.n("ShaderNodeBump", in_Strength=0.03, in_Distance=0.001)
    nb.ln(nb.noise(pos, 180.0, 2.0), bump.inputs["Height"])
    nb.ln(bump.outputs["Normal"], nb.bsdf.inputs["Normal"])
    m["weathered"] = True
    return m


def grime_material(name, tex_path, tile=0.5, rough=0.65, metal=0.0, ao_dirt=0.5, dirt_col=(0.20, 0.17, 0.13),
                   tint=(1, 1, 1), bump=0.15):
    """Tileable grimy material via UV (box projected UVs, 1 tile = 1/tile m)."""
    m = _new(name)
    # plain PBR description used by the game-engine export (export.py)
    m["exp_tex"], m["exp_tint"], m["exp_rough"], m["exp_metal"] = tex_path, list(tint), rough, metal
    nb = NB(m)
    uv = nb.n("ShaderNodeUVMap", uv_map="UVMap")
    mp = nb.n("ShaderNodeMapping", vector_type="POINT")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    nb.ln(uv.outputs["UV"], mp.inputs["Vector"])
    img = nb.image(tex_path, mp.outputs[0])
    base = img.outputs["Color"]
    if tint != (1, 1, 1):
        mm = nb.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY", clamp_result=True)
        mm.inputs[0].default_value = 1.0
        nb.ln(base, mm.inputs[6])
        mm.inputs[7].default_value = (*tint, 1.0)
        base = mm.outputs[2]
    ao = nb.n("ShaderNodeAmbientOcclusion", samples=8)
    ao.inputs["Distance"].default_value = 0.15
    crev = nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, ao.outputs["AO"], clamp=True), ao_dirt)
    col = nb.mix(crev, base, dirt_col)
    nb.ln(col, nb.bsdf.inputs["Base Color"])
    tc = nb.n("ShaderNodeTexCoord")
    r = nb.math("MULTIPLY_ADD", nb.noise(tc.outputs["Object"], 3.0, 4.0), 0.25, rough - 0.12, clamp=True)
    nb.ln(r, nb.bsdf.inputs["Roughness"])
    nb.bsdf.inputs["Metallic"].default_value = metal
    if bump > 0:
        b = nb.n("ShaderNodeBump", in_Strength=bump, in_Distance=0.002)
        nb.ln(img.outputs["Color"], b.inputs["Height"])
        nb.ln(b.outputs["Normal"], nb.bsdf.inputs["Normal"])
    return m


def wheel_material():
    m = _new("Wheel_Steel")
    m["exp_wheel"] = True
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(tc.outputs["Object"], sep.inputs[0])
    x, y, z = sep.outputs
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", z, z)))
    tread = nb.maprange(r, 0.418, 0.426)          # polished running surface
    rust = nb.noise(tc.outputs["Object"], 18.0, 5.0)
    body = nb.mix(rust, (0.16, 0.12, 0.09), (0.30, 0.20, 0.13))
    col = nb.mix(tread, body, (0.62, 0.60, 0.58))
    nb.ln(col, nb.bsdf.inputs["Base Color"])
    nb.ln(nb.math("MULTIPLY_ADD", tread, -0.45, 0.68), nb.bsdf.inputs["Roughness"])
    nb.ln(nb.math("MULTIPLY_ADD", tread, 0.7, 0.3), nb.bsdf.inputs["Metallic"])
    return m


def emission_image(name, path, strength=6.0):
    m = _new(name)
    nb = NB(m)
    img = nb.image(path)
    uv = nb.n("ShaderNodeUVMap", uv_map="UVMap")
    nb.ln(uv.outputs["UV"], img.inputs["Vector"])
    nb.ln(img.outputs["Color"], nb.bsdf.inputs["Base Color"])
    nb.ln(img.outputs["Color"], nb.bsdf.inputs["Emission Color"])
    nb.bsdf.inputs["Emission Strength"].default_value = strength
    nb.bsdf.inputs["Roughness"].default_value = 0.2
    return m


def glass(name, tint, rough=0.02):
    m = _new(name)
    nb = NB(m)
    b = nb.bsdf
    b.inputs["Base Color"].default_value = (*tint, 1)
    b.inputs["Transmission Weight"].default_value = 1.0
    b.inputs["Roughness"].default_value = rough
    b.inputs["IOR"].default_value = 1.5
    m.diffuse_color = (*tint, 0.3)
    return m


def build(tex):
    P = bl.principled
    blue = bl.srgb_to_lin(LV.BLUE)
    M = {}
    M["body"] = body_material(tex)
    M["inner"] = P("Interior_Wall", (0.80, 0.78, 0.72), 0.45)
    M["glass_side"] = glass("Glass_Side", (0.50, 0.58, 0.55))
    M["glass_front"] = glass("Glass_Front", (0.70, 0.76, 0.75))
    M["rubber"] = P("Rubber", (0.025, 0.025, 0.025), 0.75)
    M["alu"] = P("Aluminium", (0.70, 0.71, 0.72), 0.35, 1.0)
    M["gangdoor"] = P("GangwayDoor_Paint", blue, 0.38, coat=0.1)
    nb = NB(M["gangdoor"])
    nb.ln(livery_switch(nb, [tuple(bl.srgb_to_lin(LV.LIVERIES[k]["gangdoor"])) for k in LV.LIVERY_ORDER]),
          nb.bsdf.inputs["Base Color"])
    M["steel_dark"] = P("Steel_Dark", (0.06, 0.06, 0.06), 0.55, 0.6)
    M["chrome"] = P("Chrome", (0.90, 0.90, 0.90), 0.08, 1.0)
    M["stainless"] = P("Stainless", (0.62, 0.63, 0.64), 0.32, 1.0)
    M["reflector"] = P("Lamp_Reflector", (0.95, 0.95, 0.95), 0.05, 1.0)
    M["headlight_lens"] = glass("Headlight_Lens", (0.95, 0.95, 0.92), 0.05)
    M["headlight_emit"] = P("Headlight_On", (1, 1, 1), 0.3, emission=(1.0, 0.96, 0.88), emission_strength=40.0)
    M["headlight_off"] = P("Headlight_Off", (0.78, 0.78, 0.76), 0.18, 1.0)
    M["taillight"] = P("TailLight_Off", (0.25, 0.01, 0.01), 0.25)
    M["taillight_on"] = P("TailLight_On", (0.6, 0.02, 0.02), 0.25, emission=(1.0, 0.03, 0.02), emission_strength=25.0)
    M["black_plastic"] = P("Black_Plastic", (0.03, 0.03, 0.03), 0.5)
    M["dest_led"] = emission_image("LED_Front", tex["led_front"], 4.0)
    M["dest_led_side"] = emission_image("LED_Side", tex["led_side"], 4.0)
    M["underbody_gray"] = grime_material("Skirt_Grey", tex["t_underbody"], rough=0.6, tint=(1.6, 1.6, 1.6))
    M["underbody"] = grime_material("Underbody", tex["t_underbody"], rough=0.7)
    # light-grey painted end boxes below the cab ends (dirty)
    M["endbox"] = grime_material("EndBox_Grey", tex["t_roofequip"], rough=0.55, ao_dirt=0.8,
                                 dirt_col=(0.16, 0.14, 0.11), tint=(0.98, 0.99, 1.0))
    # unpainted stainless gangway frame, dulled and streaked
    M["gangway_frame"] = grime_material("GangwayFrame_Stainless", tex["t_roofequip"], rough=0.38, metal=0.85,
                                        ao_dirt=0.7, dirt_col=(0.18, 0.16, 0.13), tint=(1.05, 1.05, 1.06))
    M["label_white"] = P("Label_White", (0.8, 0.8, 0.78), 0.5)
    M["coupler"] = grime_material("Coupler", tex["t_bogie"], rough=0.55, metal=0.4)
    M["door_lamp"] = P("DoorLamp", (0.5, 0.15, 0.05), 0.2)
    M["button_green"] = P("Button_Green", (0.05, 0.4, 0.1), 0.3)
    M["button_red"] = P("Button_Red", (0.5, 0.03, 0.03), 0.3)
    M["roof_equip"] = grime_material("RoofEquip", tex["t_roofequip"], rough=0.55, ao_dirt=0.7,
                                     dirt_col=(0.12, 0.11, 0.10))
    M["roof_equip_dark"] = P("RoofEquip_Dark", (0.10, 0.10, 0.10), 0.6)
    M["exhaust"] = grime_material("Exhaust_Soot", tex["t_engine"], rough=0.8, metal=0.3, tint=(0.3, 0.28, 0.26))
    M["soot"] = P("Soot", (0.01, 0.01, 0.01), 0.95)
    M["antenna"] = P("Antenna", (0.12, 0.12, 0.13), 0.5)
    M["bogie"] = grime_material("Bogie", tex["t_bogie"], rough=0.7, ao_dirt=0.6)
    M["wheel"] = wheel_material()
    M["axle"] = P("Axle", (0.25, 0.22, 0.2), 0.5, 0.8)
    M["spring"] = grime_material("Spring", tex["t_bogie"], rough=0.6, metal=0.3)
    M["brake_shoe"] = P("BrakeShoe", (0.18, 0.12, 0.08), 0.85, 0.3)
    M["gearbox"] = grime_material("Gearbox", tex["t_engine"], rough=0.6, metal=0.2)
    M["engine"] = grime_material("Engine", tex["t_engine"], rough=0.55, metal=0.2)
    M["yellow"] = P("Yellow", (0.85, 0.62, 0.02), 0.5)
    M["pipe"] = P("Pipe", (0.10, 0.08, 0.06), 0.6, 0.5)
    M["conduit"] = P("Conduit", (0.05, 0.05, 0.05), 0.7)
    # interior
    M["floor"] = grime_material("Floor", tex["t_floor"], rough=0.75, ao_dirt=0.4, dirt_col=(0.2, 0.2, 0.22), bump=0.05)
    M["step"] = P("Step_Plate", (0.35, 0.35, 0.36), 0.45, 0.8)
    M["seat_base"] = P("Seat_Base", (0.45, 0.45, 0.47), 0.4, 0.3)
    M["moquette"] = grime_material("Moquette", tex["t_moquette"], rough=0.95, ao_dirt=0.3, dirt_col=(0.05, 0.06, 0.12),
                                   bump=0.3)
    M["partition"] = P("Partition", (0.78, 0.74, 0.66), 0.4)
    M["rack"] = P("Rack", (0.55, 0.56, 0.57), 0.35, 0.8)
    M["strap_belt"] = P("Strap_Belt", (0.15, 0.17, 0.25), 0.7)
    M["strap_handle"] = P("Strap_Handle", (0.85, 0.85, 0.82), 0.35)
    M["ceiling"] = P("Ceiling", (0.88, 0.88, 0.86), 0.5)
    M["light_cover"] = P("Light_Cover", (0.95, 0.95, 0.95), 0.3, emission=(1.0, 0.97, 0.92), emission_strength=1.5)
    M["interior_light"] = P("Interior_Light", (1, 1, 1), 0.3, emission=(1.0, 0.97, 0.92), emission_strength=8.0)
    M["advert"] = emission_image("Advert", tex["advert0"], 0.0)
    M["cab_desk"] = P("Cab_Desk", (0.22, 0.30, 0.30), 0.5)
    M["instrument"] = P("Instrument_Panel", (0.05, 0.06, 0.06), 0.4)
    M["gauge"] = emission_image("Gauge", tex["gauge"], 0.3)
    M["cab_seat"] = P("Cab_Seat", (0.08, 0.12, 0.25), 0.8)
    M["sunvisor"] = P("SunVisor", (0.15, 0.2, 0.1), 0.2, alpha=0.7)
    M["farebox"] = P("FareBox", (0.55, 0.57, 0.58), 0.35, 0.6)
    M["fare_screen"] = emission_image("Fare_Screen", tex["fare"], 2.0)
    return M
