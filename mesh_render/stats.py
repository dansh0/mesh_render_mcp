import trimesh
import numpy as np


def mesh_stats(mesh: trimesh.Trimesh, file_path: str) -> dict:
    import os
    bb = mesh.bounding_box.extents

    volume = None
    if mesh.is_watertight:
        try:
            volume = float(mesh.volume)
        except Exception:
            pass

    components = len(mesh.split(only_watertight=False))

    return {
        "file": os.path.basename(file_path),
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "is_watertight": bool(mesh.is_watertight),
        "volume_mm3": round(volume, 4) if volume is not None else None,
        "surface_area_mm2": round(float(mesh.area), 4),
        "bounding_box_mm": {
            "x": round(float(bb[0]), 4),
            "y": round(float(bb[1]), 4),
            "z": round(float(bb[2]), 4),
        },
        "euler_number": int(mesh.euler_number),
        "components": components,
    }
