# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Run the CLI (primary entry point)
uv run render_mesh.py some_part.stl --scale-bar

# Add a dependency
uv add <package>

# Run with specific options
uv run render_mesh.py mesh.obj --views front,top,iso_ne --overlay curvature --individual-views
uv run render_mesh.py mesh.stl --backend pyvista --no-stats
```

**Headless rendering uses EGL** — `PYOPENGL_PLATFORM=egl` must be set before importing pyrender. `render_mesh.py` and `trimesh_backend.py` both set this automatically via `os.environ.setdefault`. EGL is provided by `mesa-libEGL` which is present on typical Fedora/Linux desktop installs with no extra packages needed.

## Architecture

The project is not yet implemented (stub `main.py` exists). The planned module layout is:

```
mesh_render/
  base.py              # MeshRenderer ABC
  trimesh_backend.py   # trimesh + pyrender (primary backend)
  pyvista_backend.py   # PyVista (stub → implement after trimesh validated)
  views.py             # 8 standard CameraView definitions
  overlays.py          # ScaleBar, Wireframe, CurvatureMap, NormalMap, BoundingBox
  contact_sheet.py     # Pillow-based tiling of renders into one PNG
  stats.py             # Mesh analysis → JSON stdout
render_mesh.py         # CLI entry point, backend-agnostic
```

### MeshRenderer ABC (`base.py`)

Both backends implement this interface:
```python
class MeshRenderer(ABC):
    def load(self, path: str) -> None: ...
    def render_view(self, view: CameraView, **kwargs) -> np.ndarray: ...  # HxWx3 uint8
    def render_views(self, views: list[CameraView], **kwargs) -> dict[str, np.ndarray]: ...
    def set_overlay(self, overlay: Overlay) -> None: ...
    def clear_overlays(self) -> None: ...
```

### Standard Views (`views.py`)

8 `CameraView` named tuples. Six orthographic (front/back/right/left/top/bottom) + two perspective isometric (iso_ne, iso_nw). Cameras are auto-fitted to the mesh bounding sphere.

### Trimesh Backend

- Load: `trimesh.load(path, force='mesh')` — collapses scene graphs to a single mesh
- Render: `pyrender.OffscreenRenderer` with OSMesa
- Lights: one ambient + two directional (key + fill), auto-positioned
- Scale bar injected as a `trimesh.creation.box()` mesh node

### Contact Sheet (`contact_sheet.py`)

Default layout: 2 rows × 4 cols, 400×300px per cell. Output goes to `/tmp/mesh_render/<meshname>_sheet.png`.

### Stats Output

JSON to stdout with: vertices, faces, is_watertight, volume_mm3, surface_area_mm2, bounding_box_mm, euler_number, components. Units are raw file values — no conversion.

## Implementation Order

See DESIGN.md §Implementation Steps. The intended sequence: views.py → base.py → stats.py → trimesh_backend.py → contact_sheet.py → overlays.py → render_mesh.py CLI → pyvista stub.

## Dependencies

All managed via `uv`. Current deps: `trimesh`, `pyrender`, `numpy<2.0`, `Pillow`, `matplotlib`, `pyopengl`, `rtree` (required for curvature overlay).
