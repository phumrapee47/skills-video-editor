"""Blender 4.3+ studio pass for a solid bottle and inset liquid proxy.
Run on an axis-aligned, static, applied-scale asset. Save to a fresh file.
"""
import argparse
from pathlib import Path
import sys

import bpy
import bmesh
from mathutils import Vector


def material(obj):
    if obj.type != "MESH" or len(obj.material_slots) != 1 or not obj.active_material:
        raise ValueError("Expected a single material on " + obj.name)
    mat = obj.active_material.copy()
    mat.use_nodes = True
    obj.active_material = mat
    nodes = mat.node_tree.nodes
    shader = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    output = mat.node_tree.get_output_node("CYCLES")
    if not shader or not output or not any(link.from_node == shader for link in output.inputs["Surface"].links):
        raise ValueError("Use a direct Principled surface on " + obj.name)
    return mat.node_tree, shader, output


def bounds(obj, graph):
    mesh = obj.evaluated_get(graph)
    corners = [mesh.matrix_world @ Vector(p) for p in mesh.bound_box]
    return [Vector([fn(v[i] for v in corners) for i in range(3)]) for fn in (min, max)]


def polish(scene, args):
    body, liquid = (scene.objects[name] for name in (args.body, args.liquid))
    if scene.unit_settings.system == "NONE" or body == liquid or body.get("optics_applied"):
        raise ValueError("Use distinct original meshes with physical units")
    if not (1 < args.liquid_ior < args.glass_ior <= 2.5 and 0 < args.absorption <= 10):
        raise ValueError("Invalid refraction or absorption")
    graph = bpy.context.evaluated_depsgraph_get()
    lo, hi = bounds(body, graph)
    bottom, top = bounds(liquid, graph)
    gap = 0.04 / (1000 * scene.unit_settings.scale_length)
    if any(bottom[i]-lo[i] <= 2*gap or hi[i]-top[i] <= 2*gap for i in range(3)):
        raise ValueError("Liquid must be inset on every side of the glass")
    for obj in (body, liquid):
        axes = obj.matrix_world.to_3x3()
        if any(abs(axes[i][j]-int(i == j)) > 1e-5 for i in range(3) for j in range(3)):
            raise ValueError("Apply rotation and scale first")
    # Extend a copy of the liquid into the headspace. Bake the Boolean once.
    cutter = bpy.data.objects.new("Cavity", bpy.data.meshes.new_from_object(liquid.evaluated_get(graph)))
    scene.collection.objects.link(cutter)
    cutter.matrix_world = liquid.matrix_world.copy()
    extent = top-bottom
    extra = (hi.z-top.z)*0.55
    cutter.scale = [1+2*gap/extent.x, 1+2*gap/extent.y, 1+(gap+extra)/extent.z]
    center = (bottom+top)/2
    cutter.location += (center-liquid.location)*(Vector((1,1,1))-cutter.scale)
    cutter.location.z += (extra-gap)/2
    bpy.context.view_layer.update()
    mod = body.modifiers.new("Inner glass", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.update()
    shell = bpy.data.meshes.new_from_object(body.evaluated_get(graph))
    mesh = bmesh.new()
    try:
        mesh.from_mesh(shell)
        if not mesh.faces or not all(edge.is_manifold for edge in mesh.edges):
            raise ValueError("Non-manifold cavity. Use closed meshes")
        if not any(face.normal.dot(face.calc_center_median()-body.matrix_world.inverted() @ center) < 0 for face in mesh.faces):
            raise ValueError("Missing inner surface")
    finally:
        mesh.free()
    body.modifiers.clear()
    body.data = shell
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.context.view_layer.update()
    if not body.data.vertices or any((a-b).length > gap for a,b in zip((lo,hi),bounds(body,graph))):
        raise ValueError("Cavity changed the exterior. Check the input meshes")
    for obj, ior, rough in [(body,args.glass_ior,.025),(liquid,args.liquid_ior,.016)]:
        tree, shader, out = material(obj)
        for key, value in [("Base Color",(.995,.995,.995,1)), ("Transmission Weight",1),
                           ("Roughness",rough), ("Metallic",0), ("IOR",ior)]:
            if shader.inputs[key].is_linked:
                raise ValueError("Use unlinked " + key)
            shader.inputs[key].default_value = value
    volume = tree.nodes.new("ShaderNodeVolumeAbsorption")
    volume.inputs["Color"].default_value = (*args.tint,1)
    volume.inputs["Density"].default_value = args.absorption / extent.y
    tree.links.new(volume.outputs[0],out.inputs["Volume"])
    for name in args.texture:
        tree, shader, _ = material(scene.objects[name])
        if shader.inputs["Normal"].is_linked:
            raise ValueError("Existing normal map on " + name)
        noise = tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 145
        bump = tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .16
        bump.inputs["Distance"].default_value = gap*.45
        tree.links.new(noise.outputs["Fac"],bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"],shader.inputs["Normal"])
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = max(scene.cycles.max_bounces,12)
    scene.cycles.transmission_bounces = max(scene.cycles.transmission_bounces,10)
    body["optics_applied"] = True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("body")
    p.add_argument("liquid")
    p.add_argument("output",type=Path)
    p.add_argument("--texture",action="append",default=[])
    p.add_argument("--glass-ior",type=float,default=1.52)
    p.add_argument("--liquid-ior",type=float,default=1.37)
    p.add_argument("--absorption",type=float,default=1.65)
    p.add_argument("--tint",nargs=3,type=float,default=(1,.54,.13))
    args = p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if args.output.exists() or args.output.suffix != ".blend":
        p.error("Choose a new .blend path")
    if not all(0 <= c <= 1 for c in args.tint):
        p.error("Tint must be three values in [0,1]")
    polish(bpy.context.scene,args)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))


if __name__ == "__main__":
    main()
