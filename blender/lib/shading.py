"""Cycles shader helpers shared by the models: a tiny node builder, scene
switches (scene["livery"], scene["weathering"]), tileable grimy PBR
materials, wheels, glass and emissive images.  Materials carry plain PBR
hints (custom properties exp_*) for the game-engine export (lib/export.py)."""
import bpy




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


def new_material(name):
    """New material `name` (replacing one of that name)."""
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


_new = new_material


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


def wheel_material(tread_r=(0.418, 0.426), name="Wheel_Steel"):
    """Steel wheel with a polished running surface between the radii
    `tread_r` (object space, wheel axis = Y)."""
    m = _new(name)
    m["exp_wheel"] = True
    m["exp_tread_r"] = list(tread_r)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.ln(tc.outputs["Object"], sep.inputs[0])
    x, y, z = sep.outputs
    r = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", z, z)))
    tread = nb.maprange(r, tread_r[0], tread_r[1])          # polished running surface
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
