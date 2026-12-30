"""E6 系の寸法 (この場所の spec.py と shape.json) で、E5 系と共通の部品 (blender/e5/) を使えるようにする。"""
import importlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def module(name):
    """blender/e5/<name>.py を、E6 系の spec で読み込む"""
    e5 = os.path.join(ROOT, "e5")
    sys.path[:] = [HERE, e5, ROOT] + [p for p in sys.path if os.path.abspath(p or ".") not in (HERE, e5, ROOT)]
    import spec
    assert spec.ID == "e6"
    sys.path.remove(HERE)                                  # この場所の build.py などが、共通の同名のファイルを隠さないようにする
    sys.modules.pop(name, None)
    return importlib.import_module(name)
