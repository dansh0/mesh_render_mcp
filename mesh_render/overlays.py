from dataclasses import dataclass, field
from typing import Literal
import numpy as np
import trimesh
from .base import Overlay


@dataclass
class Wireframe(Overlay):
    """Render mesh edges over the shaded surface."""
    pass


@dataclass
class ScaleBar(Overlay):
    """A labeled scale bar sized to ~20% of the longest bounding dimension."""
    pass


@dataclass
class CurvatureMap(Overlay):
    """Per-vertex mean or Gaussian curvature colormap."""
    kind: Literal["mean", "gaussian"] = "mean"
    colormap: str = "plasma"


@dataclass
class NormalMap(Overlay):
    """Face normals as RGB = XYZ direction."""
    pass


@dataclass
class BoundingBox(Overlay):
    """Wireframe axis-aligned bounding box with dimension labels."""
    pass


def apply_curvature_colors(mesh: trimesh.Trimesh, kind: Literal["mean", "gaussian"] = "mean", colormap: str = "plasma") -> np.ndarray:
    """Return per-vertex RGBA uint8 colors mapped from curvature values."""
    import matplotlib.cm as cm

    if kind == "gaussian":
        curvature = trimesh.curvature.discrete_gaussian_curvature_measure(mesh, mesh.vertices, 0)
    else:
        curvature = trimesh.curvature.discrete_mean_curvature_measure(mesh, mesh.vertices, 0)

    vmin, vmax = np.percentile(curvature, [2, 98])
    if vmax == vmin:
        normalized = np.zeros_like(curvature)
    else:
        normalized = np.clip((curvature - vmin) / (vmax - vmin), 0, 1)

    cmap = cm.get_cmap(colormap)
    rgba = (cmap(normalized) * 255).astype(np.uint8)
    return rgba


def apply_normal_colors(mesh: trimesh.Trimesh) -> np.ndarray:
    """Return per-face RGBA uint8 colors from normal direction (RGB = XYZ)."""
    normals = mesh.face_normals  # Fx3, range [-1, 1]
    rgb = ((normals * 0.5 + 0.5) * 255).astype(np.uint8)
    rgba = np.concatenate([rgb, np.full((len(rgb), 1), 255, dtype=np.uint8)], axis=1)
    return rgba


def make_scale_bar_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Return a flat box trimesh representing a scale bar."""
    extents = mesh.bounding_box.extents
    bar_length = max(extents) * 0.20
    bar_height = bar_length * 0.04
    bar_depth = bar_length * 0.04

    bar = trimesh.creation.box([bar_length, bar_depth, bar_height])
    # Position in lower-left of bounding box
    origin = mesh.bounds[0]
    bar.apply_translation([
        origin[0],
        origin[1] - bar_depth * 2,
        origin[2],
    ])
    bar.visual.vertex_colors = [220, 220, 220, 255]
    return bar


def make_bounding_box_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Return a wireframe bounding box as a path/edges mesh."""
    return trimesh.creation.box(mesh.bounding_box.extents,
                                transform=mesh.bounding_box.primitive.transform)
