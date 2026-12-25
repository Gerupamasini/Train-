"""車止め（レール製の第 1 種ふう）と、速度制限標識の柱。z = 0 はレール上面。"""
import spec as S
from lib import bl
from station import _plane


def buffer_stop(name, coll, m, gauge, lod=0):
    """x = 0 が当たる面。線路は -x 側から来る。"""
    q = S.STOP
    ry = gauge / 2 + .0325
    p = []
    for s in (-1, 1):
        y = s * ry
        p.append(bl.curve_mesh(f"{name}_front{s}", coll, [(.18, y, -.15), (.18, y, q["h"])], .055, m["rail"], 6))
        p.append(bl.curve_mesh(f"{name}_brace{s}", coll, [(1.75, y, -.15), (.24, y, q["h"] - .10)], .055, m["rail"], 6))
        p.append(bl.curve_mesh(f"{name}_foot{s}", coll, [(.05, y, .02), (1.85, y, .02)], .050, m["rail"], 6))
    bx, by, bz = q["beam"]
    p.append(bl.box(name + "_beam", coll, (bx, by, bz), (0, 0, q["h"] - .13), m["wood"], bevel=0 if lod else .015, seg=1))
    n = 6
    for i in range(n):                                          # 赤白の帯
        w = by / n
        p.append(bl.box(f"{name}_band{i}", coll, (.012, w, bz * .82), (-bx / 2 - .006, -by / 2 + w * (i + .5), q["h"] - .13), m["red" if i % 2 else "white"]))
    p.append(bl.box(name + "_plate", coll, (.02, .56, .56), (.16, 0, q["h"] + .36), m["white"]))
    for a, x in ((.785, .146), (-.785, .1445)):
        p.append(bl.box(f"{name}_x{a}", coll, (.008, .62, .09), (x, 0, q["h"] + .36), m["red"], rot=(a, 0, 0)))
    p.append(bl.box(name + "_post", coll, (.05, .05, .30), (.19, 0, q["h"] + .10), m["steel"]))
    return bl.join(p, name)


def sign_post(name, coll, m, lod=0):
    """標識の柱と裏板。原点は柱の根元（施工基面）。面は sign_face。"""
    h, w = S.SIGN["h"], S.SIGN["w"]
    p = [bl.cyl(name + "_post", coll, .038, h, (0, .05, h / 2), "Z", 8 if lod else 14, m["steel"]),
         bl.box(name + "_board", coll, (w, .02, w), (0, 0, h - w / 2), m["steel"], bevel=0 if lod else .004, seg=1)]
    return bl.join(p, name)


def sign_face(name, coll, m, lod=0):
    return _plane(name, coll, S.SIGN["w"], S.SIGN["w"], -.0115, S.SIGN["h"] - S.SIGN["w"] / 2, m["white"])
