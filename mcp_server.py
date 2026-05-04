import os
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

import base64
import io
import json
import traceback
from typing import Optional

from mcp.server.fastmcp import FastMCP
from mcp.types import TextContent, ImageContent

mcp = FastMCP("mesh-render")


@mcp.tool()
def render_mesh(
    path: str,
    views: str = "all",
    overlay: Optional[str] = None,
    scale_bar: bool = True,
    size: str = "400x300",
    no_stats: bool = False,
) -> list:
    """Render a 3D mesh file (STL or OBJ) to a contact sheet image with mesh statistics.

    Returns JSON stats and a contact sheet PNG showing all standard views of the mesh.
    Use this whenever you need to visually inspect 3D geometry or get measurements.

    Args:
        path: Absolute path to the mesh file (STL or OBJ).
        views: Comma-separated view names or 'all'. Valid names: front, back, right,
               left, top, bottom, iso_ne, iso_nw.
        overlay: Optional color overlay — one of: wireframe, curvature, normals, bbox.
        scale_bar: Add a scale bar to each view (default True).
        size: Pixel dimensions per cell as WxH (default 400x300).
        no_stats: Skip mesh statistics if you only need the image.
    """
    from pathlib import Path

    mesh_path = Path(path)
    if not mesh_path.exists():
        return [TextContent(type="text", text=json.dumps({"error": f"File not found: {path}"}))]

    try:
        w, h = (int(x) for x in size.split("x"))
    except ValueError:
        return [TextContent(type="text", text=json.dumps({"error": f"Invalid size '{size}', expected WxH"}))]

    try:
        from mesh_render.trimesh_backend import TrimeshRenderer
        from mesh_render.views import VIEWS, ALL_VIEWS
        from mesh_render.overlays import Wireframe, ScaleBar, CurvatureMap, NormalMap, BoundingBox
        from mesh_render.contact_sheet import build_contact_sheet
        from mesh_render.stats import mesh_stats
        import trimesh

        renderer = TrimeshRenderer()
        renderer.load(str(mesh_path))

        _overlay_map = {
            "wireframe": Wireframe,
            "curvature": CurvatureMap,
            "normals":   NormalMap,
            "bbox":      BoundingBox,
        }
        if overlay:
            if overlay not in _overlay_map:
                return [TextContent(type="text", text=json.dumps(
                    {"error": f"Unknown overlay '{overlay}'. Valid: {list(_overlay_map)}"}))]
            renderer.set_overlay(_overlay_map[overlay]())

        if scale_bar:
            renderer.set_overlay(ScaleBar())

        if views == "all":
            view_list = ALL_VIEWS
        else:
            requested = [v.strip() for v in views.split(",")]
            unknown = [v for v in requested if v not in VIEWS]
            if unknown:
                return [TextContent(type="text", text=json.dumps(
                    {"error": f"Unknown views: {unknown}. Valid: {list(VIEWS)}"}))]
            view_list = [VIEWS[v] for v in requested]

        renders = renderer.render_views(view_list, width=w, height=h)
        renderer.close()

        sheet = build_contact_sheet(renders, cell_w=w, cell_h=h)
        buf = io.BytesIO()
        sheet.save(buf, format="PNG")
        png_b64 = base64.b64encode(buf.getvalue()).decode()

        stats: dict = {}
        if not no_stats:
            raw = trimesh.load(str(mesh_path), force="mesh")
            if isinstance(raw, trimesh.Scene):
                raw = raw.dump(concatenate=True)
            stats = mesh_stats(raw, str(mesh_path))

        return [
            TextContent(type="text", text=json.dumps(stats, indent=2)),
            ImageContent(type="image", data=png_b64, mimeType="image/png"),
        ]

    except Exception as exc:
        return [TextContent(type="text", text=json.dumps(
            {"error": str(exc), "traceback": traceback.format_exc()}))]


if __name__ == "__main__":
    mcp.run()
