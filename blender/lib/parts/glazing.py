"""Windows, window frames (gaskets), sashes and door leaves.

Local frame: origin at the centre of the opening on the outer surface, the
opening lies in the XZ plane, +Y out of the body.  A window in an end face is
the same part turned -90 deg about Z (+Y -> +X).

`conform(z) -> dy` optionally bends a part onto a non-vertical surface (body
tumble-home): every vertex moves by dy at its local height z; `cuts` are
extra horizontal slices (local z) so the bend is smooth."""
import bmesh

from lib import bl


def conform_mesh(ob, conform, cuts=()):
    if conform is None:
        return ob
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for z in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-6, plane_co=(0, 0, z),
                               plane_no=(0, 0, 1))
    for v in bm.verts:
        v.co.y += conform(v.co.z)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def gasket(coll, M, w, h, r, width=0.024, depth=0.045, inset=0.0, role="rubber", name="WindowFrame"):
    """Rubber / black window frame lining the opening: `width` wide on the
    face, `depth` deep into the opening."""
    outer = bl.rrect(w + 0.004, h + 0.004, r + 0.002, 4)
    inner = bl.rrect(w - 2 * width, h - 2 * width, max(0.005, r - width), 4)
    ob = bl.ring_prism(name, coll, outer, inner, "XZ", -depth - inset, -0.001 - inset, M[role])
    bl.shade(ob, 50)
    return [ob]


def glass(coll, M, w, h, r, inset=0.032, thick=0.008, grow=0.03, role="glass_side", name="WindowGlass"):
    """Glass pane `inset` behind the outer surface, `grow` larger than the
    opening on every side (held by the frame)."""
    ob = bl.prism(name, coll, bl.rrect(w + 2 * grow, h + 2 * grow, r + grow, 4), "XZ", -inset - thick, -inset, M[role])
    bl.shade(ob, 50)
    return [ob]


def sash(coll, M, w, h, r, y0=-0.052, y1=-0.044, role="alu", name="WindowSash"):
    """Thin inner aluminium frame line seen through fixed double glazing."""
    ob = bl.ring_prism(name, coll, bl.rrect(w - 0.04, h - 0.04, max(0.01, r - 0.02), 4),
                       bl.rrect(w - 0.075, h - 0.075, max(0.008, r - 0.035), 4), "XZ", y0, y1, M[role])
    bl.shade(ob, 40)
    return [ob]


def door_leaf(coll, M, w, h, r, win, thick=0.03, gap=0.006, inset=0.014, role="body", conform=None, cuts=(),
              name="DoorLeaf"):
    """Door leaf filling a w x h opening, with a window hole
    win = (x0, x1, z0, z1, r) relative to the opening centre."""
    outer = bl.rrect(w - 2 * gap, h - 2 * gap, max(0.004, r - gap), 4)
    wx0, wx1, wz0, wz1, wr = win
    inner = bl.rrect(wx1 - wx0, wz1 - wz0, wr, 4, (wx0 + wx1) / 2, (wz0 + wz1) / 2)
    ob = bl.ring_prism(name, coll, outer, inner, "XZ", -thick - inset, -inset, M[role])
    conform_mesh(ob, conform, cuts)
    bl.shade(ob, 40)
    return [ob]


def door_seal(coll, M, h, w=0.012, y0=-0.04, y1=-0.004, conform=None, cuts=(), name="DoorSeal"):
    """Vertical rubber edge seal of a sliding door."""
    ob = bl.prism(name, coll, bl.rrect(w, h, 0.0, 1), "XZ", y0, y1, M["rubber"])
    conform_mesh(ob, conform, cuts)
    bl.shade(ob, 40)
    return [ob]
