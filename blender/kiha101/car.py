"""KiHa 101 assembly helper: the shared lib.car.Car with the KiHa 101 livery
atlas UV mapping (see lib/car.py for naming and tagging)."""
from lib import car as _car
from lib.car import CATALOGS, CATEGORIES, livery_only, other_side, set_wpos, swap_material  # noqa: F401
from kiha101 import uvmap


class Car(_car.Car):
    def __init__(self, M, train="KiHa101"):
        super().__init__(M, train, uv=uvmap.assign)
