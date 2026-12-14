"""Gun frame (f forward, s port, z up) <-> Blender frame (X = s, Y = -f, Z = z)."""
import numpy as np
from mathutils import Vector


def P(f, s, z):
    return Vector((s, -f, z))


def to_bl(p):
    """numpy (f, s, z) -> Blender Vector."""
    return Vector((float(p[1]), float(-p[0]), float(p[2])))


def arr_to_bl(A):
    A = np.asarray(A, float)
    return np.stack([A[..., 1], -A[..., 0], A[..., 2]], axis=-1)


def from_bl(v):
    return np.array([-v[1], v[0], v[2]], float)
