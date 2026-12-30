"""E6 系（Z 編成 7 両）の検証。処理は E5 系と共通で、blender/e5/verify.py にある。

  python3 blender/e6/verify.py 
"""
import sys

import common

if __name__ == "__main__":
    common.module("verify").main(sys.argv[1:])
