"""Export every part variant as a GLB for the web builder in docs/.

    blender -b --python-exit-code 1 -P tools/export_web.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from katanaforge import build, config  # noqa: E402
from katanaforge.registry import PARTS, SLOTS  # noqa: E402

OUT = os.path.join(ROOT, "docs", "parts")
ROLES = {"Blade steel": "steel", "Fitting metal": "fitting", "Forged iron": "iron", "Ito silk": "ito",
         "Sageo silk": "sageo", "Ray skin": "same", "Saya lacquer": "lacquer", "Accent lacquer": "accent",
         "Bamboo": "bamboo"}


def uvs(obj):
    """Blade has its own UVs. Cords use (along, across); the rest get a box projection in metres."""
    me = obj.data
    if me.uv_layers:
        return
    layer = me.uv_layers.new(name="uv")
    cord = "u" in me.attributes and "w" in me.attributes
    if cord:
        u = [d.value for d in me.attributes["u"].data]
        w = [d.value for d in me.attributes["w"].data]
    for poly in me.polygons:
        axis = max(range(3), key=lambda i: abs(poly.normal[i]))
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            if cord:
                layer.data[li].uv = (u[vi] / 6, w[vi] / 2 + 0.5)
            else:
                co = me.vertices[vi].co
                layer.data[li].uv = [co[i] * 25 for i in range(3) if i != axis]


def export(slot, name, overrides):
    spec = config.resolve("monsoon", overrides={**{s: "none" for s in SLOTS if s != slot}, **overrides})
    col = build.build(spec)[slot]
    objs = list(col.objects)
    for mat in bpy.data.materials:            # the page paints its own materials, keyed by these names
        role = ROLES.get(mat.name.split(".")[0])
        if role:
            mat.node_tree.nodes.clear()
            mat.name = role
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objs:
        uvs(obj)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB",
                              use_selection=True, export_apply=True, export_attributes=False)


os.makedirs(OUT, exist_ok=True)
slots = {}
for slot in SLOTS:
    if slot == "blade":
        for variant in PARTS[slot]:
            for tip in config.CHOICES["kissaki"][1]:
                for bohi in (False, True):
                    export(slot, f"blade_{variant}_{tip}_{int(bohi)}",
                           {"blade": variant, "kissaki": tip, "bohi": bohi})
    else:
        for variant in PARTS[slot]:
            export(slot, f"{slot}_{variant}", {slot: variant})
    slots[slot] = list(PARTS[slot])

manifest = {
    "slots": slots,
    "help": {s: {n: f.help for n, f in PARTS[s].items()} for s in SLOTS},
    "choices": {k: list(v[1]) for k, v in config.CHOICES.items()},
    "colors": {k: v[1] for k, v in config.COLORS.items()},
    "defaults": config.defaults(),
    "presets": {p: config.resolve(p) for p in ("monsoon", "classic", "sakura", "kuro", "ronin")},
}
with open(os.path.join(ROOT, "docs", "manifest.json"), "w", encoding="utf-8") as fh:
    json.dump(manifest, fh, indent=1)
print("web parts written to", OUT)
