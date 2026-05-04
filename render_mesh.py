import os
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

import sys
import json
import argparse
import traceback
from pathlib import Path


def parse_args():
    p = argparse.ArgumentParser(
        description="Render a 3D mesh to a contact sheet PNG with JSON stats."
    )
    p.add_argument("mesh", help="Path to mesh file (STL, OBJ)")
    p.add_argument(
        "--views",
        default="all",
        help="Comma-separated view names or 'all' (default: all)",
    )
    p.add_argument(
        "--overlay",
        choices=["wireframe", "curvature", "normals", "bbox"],
        help="Apply a color overlay to the mesh surface",
    )
    p.add_argument("--scale-bar", action="store_true", help="Add a scale bar to each render")
    p.add_argument("--contact-sheet", default=True, action=argparse.BooleanOptionalAction,
                   help="Output a tiled contact sheet PNG (default: on)")
    p.add_argument("--individual-views", action="store_true",
                   help="Also save individual view PNGs")
    p.add_argument("--out", default=None,
                   help="Output directory (default: /tmp/mesh_render/)")
    p.add_argument("--size", default="400x300",
                   help="Image size per view WxH (default: 400x300)")
    p.add_argument("--no-stats", action="store_true", help="Skip JSON stats output")
    return p.parse_args()


def main():
    args = parse_args()
    mesh_path = Path(args.mesh)

    if not mesh_path.exists():
        print(json.dumps({"error": f"File not found: {args.mesh}"}), file=sys.stdout)
        sys.exit(1)

    try:
        w, h = (int(x) for x in args.size.split("x"))
    except ValueError:
        print(json.dumps({"error": f"Invalid --size format '{args.size}', expected WxH"}), file=sys.stdout)
        sys.exit(1)

    out_dir = Path(args.out) if args.out else Path("/tmp/mesh_render")
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = mesh_path.stem

    try:
        from mesh_render.trimesh_backend import TrimeshRenderer
        from mesh_render.views import VIEWS, ALL_VIEWS, CONTACT_SHEET_ORDER
        from mesh_render.overlays import Wireframe, ScaleBar, CurvatureMap, NormalMap, BoundingBox
        from mesh_render.contact_sheet import build_contact_sheet
        from mesh_render.stats import mesh_stats
        import trimesh

        renderer = TrimeshRenderer()
        renderer.load(str(mesh_path))

        # Overlays
        if args.overlay == "wireframe":
            renderer.set_overlay(Wireframe())
        elif args.overlay == "curvature":
            renderer.set_overlay(CurvatureMap())
        elif args.overlay == "normals":
            renderer.set_overlay(NormalMap())
        elif args.overlay == "bbox":
            renderer.set_overlay(BoundingBox())

        if args.scale_bar:
            renderer.set_overlay(ScaleBar())

        # Views to render
        if args.views == "all":
            views = ALL_VIEWS
        else:
            requested = [v.strip() for v in args.views.split(",")]
            unknown = [v for v in requested if v not in VIEWS]
            if unknown:
                print(json.dumps({"error": f"Unknown views: {unknown}. Valid: {list(VIEWS.keys())}"}))
                sys.exit(1)
            views = [VIEWS[v] for v in requested]

        renders = renderer.render_views(views, width=w, height=h)
        renderer.close()

        output_manifest: dict = {}

        # Contact sheet
        if args.contact_sheet and renders:
            sheet_path = out_dir / f"{stem}_sheet.png"
            sheet = build_contact_sheet(renders, cell_w=w, cell_h=h)
            sheet.save(str(sheet_path))
            output_manifest["output_sheet"] = str(sheet_path)

        # Individual views
        if args.individual_views:
            output_manifest["output_views"] = {}
            for name, img_arr in renders.items():
                from PIL import Image
                view_path = out_dir / f"{stem}_{name}.png"
                Image.fromarray(img_arr).save(str(view_path))
                output_manifest["output_views"][name] = str(view_path)

        # Stats + manifest
        raw_mesh = trimesh.load(str(mesh_path), force="mesh")
        if isinstance(raw_mesh, trimesh.Scene):
            raw_mesh = raw_mesh.dump(concatenate=True)

        result: dict = {}
        if not args.no_stats:
            result.update(mesh_stats(raw_mesh, str(mesh_path)))
        result.update(output_manifest)

        print(json.dumps(result, indent=2))

    except Exception as exc:
        print(traceback.format_exc(), file=sys.stderr)
        print(json.dumps({"error": str(exc)}), file=sys.stdout)
        sys.exit(1)


if __name__ == "__main__":
    main()
