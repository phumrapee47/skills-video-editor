"""Check world-space extents of evaluated rigid mesh parts against sourced dimensions.

blender -b shot.blend --python-exit-code 1 -P scripts/ad_accuracy.py -- specs.json report.json
Use an axis-aligned product at the specified frame. Dimensions include all selected
mesh vertices. Exclude unmeasured accessories. This cannot establish visual fidelity.
"""
import json
import math
import sys
from pathlib import Path


def measure(objects, depsgraph, scale):
    low = [math.inf] * 3
    high = [-math.inf] * 3
    for original in objects:
        obj = original.evaluated_get(depsgraph)
        if obj.type != "MESH" or not obj.data.vertices:
            raise ValueError("Expected a nonempty mesh: " + obj.name)
        for vertex in obj.data.vertices:
            for axis, value in enumerate(obj.matrix_world @ vertex.co):
                if not math.isfinite(value):
                    raise ValueError("Invalid geometry: " + obj.name)
                low[axis] = min(low[axis], value)
                high[axis] = max(high[axis], value)
    return {key: (hi-lo)*scale for key, lo, hi in zip("xyz", low, high)}


def audit(scene, spec, depsgraph):
    if scene.unit_settings.system == "NONE":
        raise ValueError("Set real scene units before measuring")
    scale = scene.unit_settings.scale_length * 1000
    rows = []
    if not isinstance(spec.get("source"), str) or not spec["source"].strip():
        raise ValueError("A measurement source is required")
    for check in spec["checks"]:
        names = check["objects"]
        if not isinstance(names, list) or not names or not check["mm"]:
            raise ValueError("Provide mesh names and dimensions")
        sizes = measure([scene.objects[name] for name in names], depsgraph, scale)
        tol = check["tolerance_mm"]
        if type(tol) not in (float, int) or not math.isfinite(tol) or tol < 0:
            raise ValueError("Invalid tolerance in mm")
        for axis, target in check["mm"].items():
            if axis not in sizes or type(target) not in (float, int) or not math.isfinite(target) or target <= 0:
                raise ValueError("Expected positive x, y or z dimension in mm")
            error = sizes[axis] - target
            rows.append(dict(objects=names, axis=axis, target_mm=target, actual_mm=sizes[axis],
                             delta_mm=error, tolerance_mm=tol, passed=abs(error) <= tol+1e-6))
    if not rows:
        raise ValueError("No dimensions supplied")
    return dict(source=spec["source"], frame=scene.frame_current,
                passed=all(row["passed"] for row in rows), measurements=rows)


def main():
    import bpy
    source, output = map(Path, sys.argv[sys.argv.index("--")+1:])
    if source.resolve() == output.resolve() or output.suffix.lower() != ".json":
        raise ValueError("Use a separate JSON report")
    spec = json.loads(source.read_text(encoding="utf-8"))
    scene = bpy.context.scene
    original = scene.frame_current
    try:
        scene.frame_set(spec.get("frame", original))
        result = audit(scene, spec, bpy.context.evaluated_depsgraph_get())
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        if not result["passed"]:
            raise ValueError("Outside dimension tolerance. See " + str(output))
    finally:
        scene.frame_set(original)


if __name__ == "__main__":
    main()
