"""Write .blend, .glb and per-part .stl files."""
import os

import bmesh
import bpy


def save_blend(built, path):
    for slot, col in built.items():
        col.asset_mark()
        col.asset_data.description = f"katana-forge part: {slot}"
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)


def _select(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]


def export_stl(built, folder):
    """One STL per part, in millimetres. Returns {slot: open edge count}."""
    os.makedirs(folder, exist_ok=True)
    report = {}
    for slot, col in built.items():
        objs = list(col.objects)
        _select(objs)
        bpy.ops.wm.stl_export(filepath=os.path.join(folder, f"{slot}.stl"), export_selected_objects=True,
                              global_scale=1000.0, apply_modifiers=True)
        graph = bpy.context.evaluated_depsgraph_get()
        open_edges = 0
        for obj in objs:
            bm = bmesh.new()
            bm.from_object(obj, graph)
            open_edges += sum(1 for e in bm.edges if not e.is_manifold)
            bm.free()
        report[slot] = open_edges
    return report


def export_glb(built, path):
    """Flattens materials first, so call this after rendering and saving."""
    for mat in bpy.data.materials:
        if "flat" not in mat:
            continue
        r, g, b, metal, rough = mat["flat"]
        nodes = mat.node_tree.nodes
        nodes.clear()
        out = nodes.new("ShaderNodeOutputMaterial")
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Base Color"].default_value = (r, g, b, 1)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        mat.node_tree.links.new(bsdf.outputs[0], out.inputs[0])
    _select([o for col in built.values() for o in col.objects])
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True)
