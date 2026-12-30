"""Turn a resolved spec into Blender collections, one per part."""
import math

import bpy

from . import materials, parts  # noqa: F401  (parts registers the built-ins)
from .mesh import Bow
from .registry import PARTS, SLOTS


class Context:
    """Everything a part function needs. All lengths here are metres."""

    def __init__(self, spec):
        self.spec = spec
        self.length = spec["length"] / 1000
        self.handle = spec["handle"] / 1000
        self.width = spec["width"] / 1000
        self.guard = spec["guard"] / 1000
        # sori = k * length^2 / 4 for a parabola measured against its chord
        self.bow = Bow(4 * spec["sori"] / 1000 / self.length ** 2)
        self.a, self.b = 0.0125, 0.0185          # handle half-thickness, half-height
        self.h0 = -0.0155                        # where the handle starts
        self.h1 = self.h0 - self.handle          # where it ends
        self.peg = self.h0 - self.handle * 0.2    # where the mekugi crosses handle and tang
        self.mats = materials.library(spec)
        self.col = None

    def waist(self, x):
        """Handles pinch slightly in the middle."""
        return 1 - 0.09 * math.sin(math.pi * (x - self.h0) / (self.h1 - self.h0))


def build(spec, reset=True):
    """Build the sword, emptying the file first unless `reset` is off. Returns {slot: collection}."""
    if reset:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    ctx = Context(spec)
    built = {}
    for slot in SLOTS:
        if spec[slot] == "none":
            continue
        ctx.col = bpy.data.collections.new(slot)
        scene.collection.children.link(ctx.col)
        PARTS[slot][spec[slot]](ctx)
        built[slot] = ctx.col
    return built
