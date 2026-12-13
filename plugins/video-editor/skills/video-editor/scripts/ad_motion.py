"""Blender audit for one continuous shot. No changes saved to the scene."""
import argparse
import json
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def audit(scene, base, anchor, locked, tolerance):
    original = scene.frame_current
    points, errors = [], {}
    previous = []
    scale = scene.render.resolution_percentage / 100
    width = scale * scene.render.resolution_x
    height = scale * scene.render.resolution_y
    try:
        for frame in range(scene.frame_start, scene.frame_end + 1):
            scene.frame_set(frame)
            camera = scene.camera
            transform = base.matrix_world.copy()
            if not points:
                first = transform.copy()
            if any(abs(a-b) > 1e-5 for row, ref in zip(transform, first) for a, b in zip(row, ref)):
                errors.setdefault("base moved in world space", frame)
            pixels = []
            for obj in (base, anchor):
                p = world_to_camera_view(scene, camera, obj.matrix_world.translation)
                if not (camera.data.clip_start <= p.z <= camera.data.clip_end and 0 <= p.x <= 1 and 0 <= p.y <= 1):
                    errors.setdefault(obj.name + " origin outside view", frame)
                pixels.append(Vector((p.x * width, (1-p.y) * height)))
            if not points:
                start = pixels[0].copy()
            if locked and (pixels[0]-start).length > tolerance:
                errors.setdefault("locked base drifts on screen", frame)
            if len(previous) == 2:
                for i, obj in enumerate((base, anchor)):
                    if (pixels[i]-2*previous[1][i]+previous[0][i]).length > tolerance:
                        errors.setdefault(obj.name + " abrupt screen acceleration", frame)
            previous = (previous + [pixels])[-2:]
            points.append(dict(frame=frame, base=list(pixels[0]), anchor=list(pixels[1])))
    finally:
        scene.frame_set(original)
    return dict(first_faults=errors, samples=points)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("anchor")
    parser.add_argument("output")
    parser.add_argument("--locked", action="store_true")
    parser.add_argument("--tolerance", type=float, default=1.5)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene = bpy.context.scene
    if not 0 < args.tolerance < float("inf"):
        raise ValueError("Positive finite tolerance required")
    result = audit(scene, scene.objects[args.base], scene.objects[args.anchor], args.locked, args.tolerance)
    Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf8")
    if result["first_faults"]:
        raise RuntimeError(str(result["first_faults"]))
