from dataclasses import dataclass
from typing import Literal
import numpy as np


@dataclass(frozen=True)
class CameraView:
    name: str
    direction: np.ndarray   # unit vector pointing FROM camera TO origin
    up: np.ndarray
    projection: Literal["orthographic", "perspective"]

    def __eq__(self, other):
        if not isinstance(other, CameraView):
            return False
        return (
            self.name == other.name
            and np.array_equal(self.direction, other.direction)
            and np.array_equal(self.up, other.up)
            and self.projection == other.projection
        )

    def __hash__(self):
        return hash((self.name, tuple(self.direction), tuple(self.up), self.projection))


def _v(x, y, z):
    return np.array([x, y, z], dtype=float)


VIEWS: dict[str, CameraView] = {
    "front":   CameraView("front",   _v( 0,  1,  0), _v(0, 0, 1), "orthographic"),
    "back":    CameraView("back",    _v( 0, -1,  0), _v(0, 0, 1), "orthographic"),
    "right":   CameraView("right",   _v( 1,  0,  0), _v(0, 0, 1), "orthographic"),
    "left":    CameraView("left",    _v(-1,  0,  0), _v(0, 0, 1), "orthographic"),
    "top":     CameraView("top",     _v( 0,  0,  1), _v(0, 1, 0), "orthographic"),
    "bottom":  CameraView("bottom",  _v( 0,  0, -1), _v(0, 1, 0), "orthographic"),
    "iso_ne":  CameraView("iso_ne",  _v( 1,  1,  1), _v(0, 0, 1), "perspective"),
    "iso_nw":  CameraView("iso_nw",  _v(-1,  1,  1), _v(0, 0, 1), "perspective"),
}

ALL_VIEWS = list(VIEWS.values())

CONTACT_SHEET_ORDER = ["front", "right", "top", "iso_ne", "back", "left", "bottom", "iso_nw"]
