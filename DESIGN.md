# mesh_render — Design Document

## Purpose

A fast, agentic mesh rendering tool that gives Claude visual snapshots of 3D mesh files
(STL, OBJ, PLY, etc.) so it can analyze geometry, give feedback, and iterate on designs
with immediate visual confirmation. The primary consumer is Claude itself, invoked via
a single CLI command during a conversation.

---

## Goals

1. **Agentic use**: Claude calls `uv run render_mesh.py mesh.obj` and immediately reads
   the output images. No human in the loop required.
2. **Fast**: Full contact sheet (all standard views) in ~1–3 seconds.
3. **Token efficient**: Default output is one contact sheet PNG + a JSON stats block.
   Individual views only on request.
4. **Analysis-ready**: Mesh stats (vertex/face count, surface area, volume, watertightness,
   bounding box) emitted as JSON to stdout alongside images.
5. **Modular backend**: trimesh + pyrender is the primary implementation. PyVista can be
   swapped in with no changes to CLI or calling code.

---

## Architecture

```
mesh_render/
  __init__.py
  base.py              # MeshRenderer abstract base class
  trimesh_backend.py   # trimesh + pyrender implementation
  pyvista_backend.py   # PyVista implementation (stub → full later)
  views.py             # Standard camera view definitions
  overlays.py          # Scale bar, wireframe, curvature helpers
  contact_sheet.py     # Tile individual renders into one image (Pillow)
  stats.py             # Mesh analysis → JSON (trimesh-based)
render_mesh.py         # CLI entry point (thin wrapper, backend-agnostic)
```

### Key interface — `MeshRenderer` (base.py)

```python
class MeshRenderer(ABC):
    def load(self, path: str) -> None: ...
    def render_view(self, view: CameraView, **kwargs) -> np.ndarray: ...  # returns HxWx3 uint8
    def render_views(self, views: list[CameraView], **kwargs) -> dict[str, np.ndarray]: ...
    def set_overlay(self, overlay: Overlay) -> None: ...
    def clear_overlays(self) -> None: ...
```

Both backends implement this interface. `render_mesh.py` selects the backend via
`--backend trimesh` (default) or `--backend pyvista`.

---

## Standard Camera Views (views.py)

Eight views as `CameraView` named tuples (name, position direction, up vector, projection):

| Name     | Direction      | Projection   |
|----------|----------------|--------------|
| front    | +Y axis        | orthographic |
| back     | -Y axis        | orthographic |
| right    | +X axis        | orthographic |
| left     | -X axis        | orthographic |
| top      | +Z axis        | orthographic |
| bottom   | -Z axis        | orthographic |
| iso_ne   | (+1,+1,+1)     | perspective  |
| iso_nw   | (-1,+1,+1)     | perspective  |

Cameras are auto-fitted to the mesh bounding sphere so any mesh size works.

---

## Overlays (overlays.py)

Each overlay is a small scene addition, compatible with both backends:

- **ScaleBar**: a flat box + text label sized to ~20% of the longest bounding dimension,
  placed in the lower-left of the scene. Built from trimesh primitives so it works
  in both backends.
- **Wireframe**: edge rendering over the shaded mesh (toggle on/off).
- **CurvatureMap**: mean or Gaussian curvature as a per-vertex colormap. Uses
  `trimesh.curvature` for computation; color is mapped via matplotlib colormap.
- **NormalMap**: face normals visualized as colored surface (RGB = XYZ direction).
- **BoundingBox**: a wireframe box showing the axis-aligned bounding box with
  dimension labels on each axis.

---

## Trimesh + pyrender Backend (trimesh_backend.py)

- Load mesh: `trimesh.load(path, force='mesh')`
- Render: `pyrender.OffscreenRenderer` with `PYOPENGL_PLATFORM=osmesa` for headless
- Lights: one ambient + two directional (key + fill) auto-positioned
- Camera: `pyrender.OrthographicCamera` or `PerspectiveCamera` per view
- Scale bar: injected as a separate `trimesh.creation.box()` mesh node in the scene

Key env var for headless (no display): `PYOPENGL_PLATFORM=egl`
This must be set before importing pyrender. Both `render_mesh.py` and `trimesh_backend.py` set it automatically via `os.environ.setdefault`. No system packages needed beyond what ships with a standard Fedora/Linux mesa install.

---

## PyVista Backend (pyvista_backend.py)

Implements the same `MeshRenderer` interface using PyVista's `pyvista.Plotter` with
`off_screen=True`. PyVista has built-in:
- `add_scalar_bar()` for overlays
- `show_bounds()` for bounding box with labels
- `camera_position` presets

Stub initially — implement once trimesh backend is validated.

---

## Contact Sheet (contact_sheet.py)

Tiles renders into a single image using Pillow:
- Default layout: 2 rows × 4 cols (orthographic top row, iso + detail bottom row)
- Each cell has a label (view name) in the corner
- Configurable cell size (default 400×300px per view)
- Output: single PNG at `--out` path (default: `/tmp/mesh_render/<meshname>_sheet.png`)

---

## Stats Output (stats.py)

Printed as JSON to stdout. Example:

```json
{
  "file": "part.obj",
  "vertices": 1842,
  "faces": 3680,
  "is_watertight": true,
  "volume_mm3": 12453.2,
  "surface_area_mm2": 4821.7,
  "bounding_box_mm": {"x": 42.1, "y": 18.3, "z": 11.0},
  "euler_number": 2,
  "components": 1
}
```

Units are whatever the file uses — no unit conversion, just raw values. The user can
tell Claude what units the model is in.

---

## CLI (render_mesh.py)

```
usage: render_mesh.py [-h] mesh
                      [--views VIEWS]
                      [--overlay {wireframe,curvature,normals,bbox}]
                      [--scale-bar]
                      [--contact-sheet / --no-contact-sheet]
                      [--individual-views]
                      [--out DIR]
                      [--size WxH]
                      [--backend {trimesh,pyvista}]
                      [--no-stats]

positional arguments:
  mesh          Path to mesh file (STL, OBJ)

options:
  --views       Comma-separated view names or 'all' (default: all)
  --overlay     Apply a color overlay to the mesh surface
  --scale-bar   Add a scale bar widget to each render
  --out         Output directory (default: /tmp/mesh_render/)
  --size        Image size per view WxH (default: 400x300)
  --backend     Renderer backend (default: trimesh)
  --no-stats    Skip JSON stats output
```

**Default invocation** (what Claude will call most of the time):
```
uv run render_mesh.py some_part.stl --scale-bar
```
Outputs: `stdout` JSON stats + `/tmp/mesh_render/some_part_sheet.png`

---

## Dependencies

```toml
# pyproject.toml — managed via uv
dependencies = [
    "trimesh>=4.0",
    "pyrender>=0.1.45",
    "numpy>=1.24,<2.0",
    "Pillow>=10.0",
    "matplotlib>=3.7",
    "pyopengl>=3.1",
    "rtree>=1.4.1",   # required for curvature overlay (trimesh face_adjacency_tree)
]
```

No system packages required for headless rendering — EGL is used via `PYOPENGL_PLATFORM=egl` and is available on standard Fedora/Linux mesa installs.

---

## Implementation Steps

1. **Install dependencies** — `uv add trimesh pyrender numpy Pillow matplotlib pyopengl`,
   verify OSMesa is available on the system.
2. **`views.py`** — Define `CameraView` dataclass and the 8 standard views.
3. **`base.py`** — Write `MeshRenderer` ABC with `load`, `render_view`, `render_views`,
   `set_overlay`, `clear_overlays`.
4. **`stats.py`** — Implement mesh stats extraction using trimesh (no rendering needed).
5. **`trimesh_backend.py`** — Implement `TrimeshRenderer`:
   - Headless pyrender setup (OSMesa)
   - Camera auto-fit to bounding sphere
   - Per-view render loop
   - Overlay pipeline (wireframe, curvature, scale bar)
6. **`contact_sheet.py`** — Tile renders into a labeled grid with Pillow.
7. **`overlays.py`** — Implement `ScaleBar`, `BoundingBox`, `CurvatureMap`, `NormalMap`.
8. **`render_mesh.py`** — Wire up CLI, backend selection, output.
9. **`pyvista_backend.py`** — Stub implementing the ABC (raises `NotImplementedError`
   on render), fills in fully once trimesh backend is validated.
10. **Test** with a known STL/OBJ file, verify contact sheet output and JSON stats.

---

## Agentic Usage Examples

After the tool is built, Claude will invoke it like this during conversations:

```python
# "Tell me about this mesh"
result = bash("uv run render_mesh.py part.stl --scale-bar")
# → reads /tmp/mesh_render/part_sheet.png + parses stdout JSON

# "Make it 20% taller and show me"
# ... modify file ...
result = bash("uv run render_mesh.py part_v2.stl --scale-bar")
# → compares new sheet with previous

# "Show me the curvature"
result = bash("uv run render_mesh.py part.stl --overlay curvature --individual-views")
```

---

## Notes & Constraints

- The script must work headless (no display server). Always set `PYOPENGL_PLATFORM=osmesa`
  before importing pyrender.
- `trimesh.load(..., force='mesh')` collapses scene graphs into a single mesh — needed
  for OBJ files with multiple objects. If multi-body analysis is needed later, use
  `force='scene'` and iterate.
- Unit handling: trimesh does not enforce units. The stats JSON reports raw values.
  Claude should ask the user for units if they matter for analysis.
- Large meshes (>1M faces): add a `--decimate N` option later to reduce to N faces for
  faster rendering while keeping analysis on the original.
