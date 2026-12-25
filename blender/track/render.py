"""線路キットの確認用レンダー（models/track/renders/）。  python3 blender/track/render.py [種類...]"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from lib import preview     # noqa: E402
import build as B           # noqa: E402
import spec as S            # noqa: E402

OUT = os.path.join(preview.ROOT, "models", "track", "renders")

if __name__ == "__main__":
    kinds = list(S.VARIANTS) + ["turnout"]
    for k in [a for a in sys.argv[1:] if a in kinds] or kinds:
        root = B.build(k)
        preview.setup(-root.get("formation", .36))
        far = 1.0 if k != "turnout" else 1.3
        preview.shot(os.path.join(OUT, f"track_{k}.png"), (-3.6 * far, -2.6 * far, 1.5 * far), (.2, 0, -.25), 34)
        if k == "narrow":
            preview.shot(os.path.join(OUT, "track_narrow_close.png"), (-1.0, -1.15, .32), (-.1, -.50, -.13), 40)
