import os
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

import numpy as np
import trimesh
import pyrender

from .base import MeshRenderer, Overlay
from .views import CameraView
from .overlays import (
    Wireframe, ScaleBar, CurvatureMap, NormalMap, BoundingBox,
    apply_curvature_colors, apply_normal_colors,
    make_scale_bar_mesh, make_bounding_box_mesh,
)

_AMBIENT = np.array([0.3, 0.3, 0.3])
_KEY_INTENSITY = 5.0
_FILL_INTENSITY = 2.0
_BG_COLOR = np.array([0.15, 0.15, 0.15, 1.0])
_MESH_COLOR = np.array([180, 180, 180, 255], dtype=np.uint8)


def _camera_pose(direction: np.ndarray, up: np.ndarray, distance: float, center: np.ndarray | None = None) -> np.ndarray:
    """
    Build a 4x4 pose matrix for a camera positioned at (center + direction * distance)
    and looking toward center.

    Column convention: [X=right, Y=up, Z=camera-Z, T=position].
    Camera looks along its -Z axis, so column 2 = direction (the view target direction
    reversed), giving view direction = -col2 = -direction (toward center).
    """
    if center is None:
        center = np.zeros(3)
    direction = direction / np.linalg.norm(direction)

    # Camera Z axis in world space: camera looks along -Z, so column 2 = direction
    # so that -col2 = -direction points from camera toward center.
    z = direction

    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-8:
        alt = np.array([0.0, 1.0, 0.0]) if abs(up[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        x = np.cross(alt, z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)

    pose = np.eye(4)
    pose[:3, 0] = x
    pose[:3, 1] = y
    pose[:3, 2] = z
    pose[:3, 3] = center + direction * distance
    return pose


class TrimeshRenderer(MeshRenderer):
    def __init__(self):
        self._mesh: trimesh.Trimesh | None = None
        self._overlays: list[Overlay] = []
        self._renderer: pyrender.OffscreenRenderer | None = None

    def load(self, path: str) -> None:
        loaded = trimesh.load(path, force="mesh")
        if isinstance(loaded, trimesh.Scene):
            loaded = loaded.dump(concatenate=True)
        self._mesh = loaded

    def set_overlay(self, overlay: Overlay) -> None:
        self._overlays.append(overlay)

    def clear_overlays(self) -> None:
        self._overlays = []

    def render_view(self, view: CameraView, width: int = 400, height: int = 300, **kwargs) -> np.ndarray:
        return self.render_views([view], width, height, **kwargs)[view.name]

    def render_views(
        self,
        views: list[CameraView],
        width: int = 400,
        height: int = 300,
        **kwargs,
    ) -> dict[str, np.ndarray]:
        if self._mesh is None:
            raise RuntimeError("No mesh loaded — call load() first")

        if self._renderer is None or self._renderer.viewport_width != width or self._renderer.viewport_height != height:
            if self._renderer is not None:
                self._renderer.delete()
            self._renderer = pyrender.OffscreenRenderer(width, height)

        results = {}
        for view in views:
            results[view.name] = self._render_single(view, width, height)
        return results

    def _build_scene(self, view: CameraView, width: int, height: int) -> pyrender.Scene:
        mesh = self._mesh

        has_curvature = any(isinstance(o, CurvatureMap) for o in self._overlays)
        has_normals = any(isinstance(o, NormalMap) for o in self._overlays)
        has_wireframe = any(isinstance(o, Wireframe) for o in self._overlays)
        has_scale_bar = any(isinstance(o, ScaleBar) for o in self._overlays)
        has_bbox = any(isinstance(o, BoundingBox) for o in self._overlays)

        scene = pyrender.Scene(ambient_light=_AMBIENT, bg_color=_BG_COLOR)

        render_mesh = mesh.copy()

        if has_curvature:
            ov = next(o for o in self._overlays if isinstance(o, CurvatureMap))
            colors = apply_curvature_colors(mesh, ov.kind, ov.colormap)
            render_mesh.visual = trimesh.visual.ColorVisuals(mesh=render_mesh, vertex_colors=colors)
        elif has_normals:
            colors = apply_normal_colors(mesh)
            render_mesh.visual = trimesh.visual.ColorVisuals(mesh=render_mesh, face_colors=colors)
        else:
            vertex_colors = np.tile(_MESH_COLOR, (len(render_mesh.vertices), 1))
            render_mesh.visual = trimesh.visual.ColorVisuals(mesh=render_mesh, vertex_colors=vertex_colors)

        py_mesh = pyrender.Mesh.from_trimesh(render_mesh, smooth=not has_normals, wireframe=has_wireframe)
        scene.add(py_mesh)

        if has_scale_bar:
            bar = make_scale_bar_mesh(mesh)
            bar_colors = np.tile(np.array([220, 220, 220, 255], dtype=np.uint8), (len(bar.vertices), 1))
            bar.visual = trimesh.visual.ColorVisuals(mesh=bar, vertex_colors=bar_colors)
            scene.add(pyrender.Mesh.from_trimesh(bar, smooth=False))

        if has_bbox:
            bbox_mesh = make_bounding_box_mesh(mesh)
            bbox_colors = np.tile(np.array([255, 220, 0, 255], dtype=np.uint8), (len(bbox_mesh.vertices), 1))
            bbox_mesh.visual = trimesh.visual.ColorVisuals(mesh=bbox_mesh, vertex_colors=bbox_colors)
            scene.add(pyrender.Mesh.from_trimesh(bbox_mesh, wireframe=True))

        # Auto-fit camera to bounding sphere
        sphere_center = mesh.bounding_sphere.center
        sphere_radius = mesh.bounding_sphere.primitive.radius

        if view.projection == "orthographic":
            camera_distance = sphere_radius * 3.0
            mag = sphere_radius * 1.1
            camera = pyrender.OrthographicCamera(xmag=mag, ymag=mag, znear=0.01, zfar=camera_distance * 4)
        else:
            # Perspective: keep sphere within yfov
            camera_distance = sphere_radius * 3.5
            camera = pyrender.PerspectiveCamera(yfov=np.radians(40), znear=0.01, zfar=camera_distance * 4)

        cam_pose = _camera_pose(view.direction, view.up, camera_distance, center=sphere_center)
        scene.add(camera, pose=cam_pose)

        scene.add(pyrender.DirectionalLight(color=np.ones(3), intensity=_KEY_INTENSITY), pose=cam_pose)

        fill_pose = _camera_pose(-view.direction, view.up, camera_distance, center=sphere_center)
        scene.add(pyrender.DirectionalLight(color=np.ones(3), intensity=_FILL_INTENSITY), pose=fill_pose)

        return scene

    def _render_single(self, view: CameraView, width: int, height: int) -> np.ndarray:
        scene = self._build_scene(view, width, height)
        flags = pyrender.RenderFlags.NONE
        if any(isinstance(o, Wireframe) for o in self._overlays):
            flags |= pyrender.RenderFlags.ALL_WIREFRAME
        color, _ = self._renderer.render(scene, flags=flags)
        return color

    def close(self) -> None:
        if self._renderer is not None:
            self._renderer.delete()
            self._renderer = None
