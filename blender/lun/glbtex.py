"""Make the textures inside an exported GLB lighter (no Blender needed).

The weathered finish's base colour atlases are noisy and large as PNG, and
the LOD1 file would otherwise carry the same 8K atlases as LOD0.

  compact(path)             base colour images -> JPEG
  compact(path, scale=0.5)  also halves every image (the LOD1 files)

python3 blender/lun/glbtex.py <file.glb> [--half]
"""
import io
import json
import struct
import sys

from PIL import Image

JPEG_QUALITY = 90


def _read(path):
    with open(path, "rb") as f:
        data = f.read()
    magic, version, _ = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, path
    off, js, binary = 12, None, b""
    while off < len(data):
        n, kind = struct.unpack_from("<I4s", data, off)
        chunk = data[off + 8: off + 8 + n]
        if kind == b"JSON":
            js = json.loads(chunk)
        elif kind == b"BIN\x00":
            binary = chunk
        off += 8 + n
    return js, binary


def _write(path, js, binary):
    jb = json.dumps(js, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    jb += b" " * (-len(jb) % 4)
    binary += b"\x00" * (-len(binary) % 4)
    total = 12 + 8 + len(jb) + 8 + len(binary)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(jb), b"JSON"))
        f.write(jb)
        f.write(struct.pack("<I4s", len(binary), b"BIN\x00"))
        f.write(binary)


def _recode(raw, name, mime, scale):
    im = Image.open(io.BytesIO(raw))
    im.load()
    if scale != 1.0:
        w, h = im.size
        im = im.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    base = (name or "").endswith("basecolor")
    if scale == 1.0 and not base:
        return raw, mime
    if base or mime == "image/jpeg":
        out = io.BytesIO()
        im.convert("RGB").save(out, "JPEG", quality=JPEG_QUALITY, optimize=True)
        return out.getvalue(), "image/jpeg"
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue(), "image/png"


def compact(path, scale=1.0):
    js, binary = _read(path)
    images = js.get("images", [])
    new_bytes = {}
    for im in images:
        if "bufferView" not in im:
            continue
        bv = js["bufferViews"][im["bufferView"]]
        raw = binary[bv.get("byteOffset", 0): bv.get("byteOffset", 0) + bv["byteLength"]]
        mime = im.get("mimeType", "image/png")
        data, mime = _recode(raw, im.get("name"), mime, scale)
        new_bytes[im["bufferView"]] = data
        im["mimeType"] = mime
    # rebuild the binary chunk with every buffer view 4-byte aligned
    out = bytearray()
    for i, bv in enumerate(js["bufferViews"]):
        if i in new_bytes:
            data = new_bytes[i]
        else:
            o = bv.get("byteOffset", 0)
            data = binary[o: o + bv["byteLength"]]
        out += b"\x00" * (-len(out) % 4)
        bv["byteOffset"] = len(out)
        bv["byteLength"] = len(data)
        out += data
    js["buffers"][0]["byteLength"] = len(out)
    _write(path, js, bytes(out))


if __name__ == "__main__":
    compact(sys.argv[1], 0.5 if "--half" in sys.argv[2:] else 1.0)
