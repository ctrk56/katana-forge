"""Render the variation sheets used in the README.

    blender -b --python-exit-code 1 -P tools/showcase.py
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from katanaforge import build, config, scene  # noqa: E402
from katanaforge.registry import PARTS, SLOTS  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")
SAMPLES = int(os.environ.get("SPP", "96"))


def shoot(objects, name, width):
    """Frame everything on the table straight on and render."""
    built = {"all": type("Group", (), {"objects": objects})}
    scene.frame(built, None, "sheet", width)
    bpy.context.scene.cycles.samples = SAMPLES
    bpy.context.scene.render.filepath = os.path.join(OUT, name)
    bpy.ops.render.render(write_still=True)


def only(slots, **extra):
    return config.resolve(overrides={**{s: "none" for s in SLOTS if s not in slots}, **extra})


def part_sheet(slot, name, columns, pitch, turn=True):
    """Every variant of one slot, face on and labelled."""
    objects = []
    for i, variant in enumerate(PARTS[slot]):
        col = build.build(only([slot], **{slot: variant}), reset=i == 0)[slot]
        objs = list(col.objects)
        col.name = f"{slot}_{variant}"
        lo, hi = scene._corners(objs)
        centre = (lo + hi) / 2
        spin = Matrix.Rotation(math.pi / 2 if turn else 0, 3, "Z")
        cell = Vector(((i % columns) * pitch[0], 0, -(i // columns) * pitch[1]))
        for obj in objs:
            obj.rotation_euler = spin.to_euler()
            obj.location = cell + centre - spin @ centre - centre
        scene._rest(objs)
        scene.label(variant.upper(), cell.x, cell.z - pitch[1] * (0.45 if turn else 0.3), pitch[0] * 0.085)
        objects += objs
    scene.studio()
    objects += [o for o in bpy.context.scene.collection.objects if o.name.startswith("label_")]
    shoot(objects, name, 1800)


def lineup(presets):
    """Complete swords from different presets, one above another."""
    objects = []
    for i, preset in enumerate(presets):
        spec = config.resolve(preset, overrides={"sageo": "coil"})
        built = build.build(spec, reset=i == 0)
        row = -i * 0.125
        blade = [o for s, c in built.items() if s not in scene.SCABBARD for o in c.objects]
        sheath = [o for s in scene.SCABBARD if s in built for o in built[s].objects]
        for obj in blade:
            obj.location = (0, 0, row)
        for obj in sheath:
            obj.location = (0.93, 0, row)
        for i_, col in enumerate(built.values()):
            col.name = f"{preset}_{i_}"
        scene._rest(blade)
        scene._rest(sheath)
        scene.label(preset.upper(), -0.40, row + 0.008, 0.026)
        objects += blade + sheath
    scene.studio()
    objects += [o for o in bpy.context.scene.collection.objects if o.name.startswith("label_")]
    shoot(objects, "lineup.png", 2400)


os.makedirs(OUT, exist_ok=True)
which = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["guards", "ornaments", "lineup"]
if "guards" in which:
    part_sheet("tsuba", "guards.png", 3, (0.11, 0.118))
if "ornaments" in which:
    part_sheet("menuki", "ornaments.png", 3, (0.085, 0.06), turn=False)
if "lineup" in which:
    lineup(["monsoon", "classic", "sakura", "kuro", "ronin"])
