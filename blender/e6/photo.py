"""E6 系（Z 編成 7 両）の写真計測。処理は E5 系と共通で、blender/e5/photo.py にある。

  python3 blender/e6/photo.py [--solve]
"""
import sys

import common

if __name__ == "__main__":
    common.module("photo").main(sys.argv[1:], common.HERE)
