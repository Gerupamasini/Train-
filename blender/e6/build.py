"""E6 系（Z 編成 7 両）の組み立ての確認。処理は E5 系と共通で、blender/e5/build.py にある。

  python3 blender/e6/build.py [light]
"""
import sys

import common

if __name__ == "__main__":
    common.module("build").main(sys.argv[1:])
