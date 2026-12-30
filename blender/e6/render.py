"""E6 系（Z 編成 7 両）のレンダー。処理は E5 系と共通で、blender/e5/render.py にある。

  python3 blender/e6/render.py [視点 ...] [--draft] [--reuse]
"""
import sys

import common

if __name__ == "__main__":
    common.module("render").main(sys.argv[1:])
