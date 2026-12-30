"""建物のマテリアル（glTF にそのまま出せる PBR）。外壁は窓 1 つ分の画像で、色は建物ごとに掛ける。"""
import os

from PIL import Image, ImageDraw

from lib import bl, pbr

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "building", "textures")


def facades():
    os.makedirs(TEX, exist_ok=True)
    out = {}

    def new(name, w, h, bg):
        im = Image.new("RGB", (w, h), bg)
        out[name] = (im, os.path.join(TEX, f"{name}_basecolor.png"))
        return ImageDraw.Draw(im)

    def glass(d, a, b, light=(92, 106, 118), dark=(56, 66, 76)):
        """空の映り込んだ窓"""
        d.rectangle([*a, *b], fill=dark)
        w, h = b[0] - a[0], b[1] - a[1]
        d.polygon([a, (a[0] + w * .42, a[1]), (a[0] + w * .15, b[1]), (a[0], b[1])], fill=light)

    # 木造の家: 横張りの外壁と、引き違い窓
    d = new("house", 256, 208, (228, 228, 224))
    for y in range(0, 208, 16):
        d.line([0, y, 255, y], fill=(208, 208, 204))
    d.rectangle([70, 58, 186, 140], fill=(198, 200, 202))
    glass(d, (76, 64), (180, 134))
    d.rectangle([125, 64, 131, 134], fill=(198, 200, 202))
    d.rectangle([68, 140, 188, 145], fill=(176, 176, 172))
    d.rectangle([0, 200, 255, 207], fill=(196, 194, 188))
    # 鉄筋コンクリートの集合住宅・ビル: 掃き出し窓とベランダの腰壁
    d = new("rc", 256, 220, (230, 228, 222))
    d.rectangle([20, 26, 236, 150], fill=(120, 120, 118))
    glass(d, (34, 34), (222, 150))
    d.rectangle([124, 34, 131, 150], fill=(206, 206, 204))
    d.rectangle([8, 118, 248, 176], fill=(214, 212, 206))
    d.rectangle([8, 118, 248, 122], fill=(178, 178, 176))
    d.rectangle([8, 176, 248, 182], fill=(150, 149, 145))
    d.rectangle([0, 0, 255, 6], fill=(204, 202, 196))
    # 事務所ビル: 横に続く窓
    d = new("office", 256, 290, (224, 224, 222))
    glass(d, (0, 74), (255, 208), (104, 122, 138), (58, 72, 86))
    for x in (0, 124, 248):
        d.rectangle([x, 74, x + 7, 208], fill=(170, 174, 178))
    d.rectangle([0, 68, 255, 73], fill=(182, 182, 180))
    d.rectangle([0, 209, 255, 215], fill=(196, 196, 194))
    # 工場・倉庫: 縦の折板と、上のほうの窓
    d = new("shed", 512, 512, (222, 222, 218))
    for x in range(0, 512, 32):
        d.rectangle([x, 0, x + 10, 511], fill=(204, 204, 200))
        d.line([x + 11, 0, x + 11, 511], fill=(186, 186, 182))
    d.rectangle([130, 90, 382, 170], fill=(176, 178, 178))
    glass(d, (138, 98), (374, 162))
    for x in (194, 252, 310):
        d.rectangle([x, 98, x + 6, 162], fill=(176, 178, 178))
    d.rectangle([0, 474, 511, 511], fill=(168, 166, 160))
    # 屋根: 瓦・金属板の列（横 1 m × 縦 1 m）
    d = new("tile", 128, 128, (236, 236, 236))
    for y in range(0, 128, 32):
        d.rectangle([0, y, 127, y + 5], fill=(196, 196, 196))
        d.line([0, y + 6, 127, y + 6], fill=(250, 250, 250))
    for x in range(0, 128, 32):
        d.line([x, 0, x, 127], fill=(214, 214, 214))
    for im, p in out.values():
        q = f"{p}.{os.getpid()}.png"
        im.save(q, optimize=True)
        os.replace(q, p)
    return {k: p for k, (_, p) in out.items()}


def _image(name, path, rough):
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b, t = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexImage")
    t.image = pbr._image(path, False)
    b.inputs["Roughness"].default_value = rough
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    return m


def build():
    f = facades()
    m = {k: _image(f"Building_{k}", f[k], .75) for k in ("house", "rc", "office", "shed")}
    m["tile"] = _image("Building_tile", f["tile"], .6)
    m["plain"] = bl.principled("Building_plain", (222, 222, 218), .8, srgb=True)
    m["flat"] = bl.principled("Building_flat", (228, 228, 226), .9, srgb=True)
    for k in ("tile", "plain"):
        m[k].use_backface_culling = False
    return m
