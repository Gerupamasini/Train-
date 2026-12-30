"""E6 系（Z 編成 7 両）の書き出し。処理は E5 系と共通で、blender/e5/export.py にある。

  python3 blender/e6/export.py [lod0 | lod1]
"""
import sys

import common

if __name__ == "__main__":
    common.module("export").main(sys.argv[1:])
