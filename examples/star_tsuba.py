"""Your own guard in ten lines.

    blender -b -P forge.py -- -plugin examples/star_tsuba.py -tsuba star -render full
"""
import math

from katanaforge.parts.tsuba import plate, ring
from katanaforge.registry import part


@part("tsuba", "star", "five point star")
def star(ctx):
    r = ctx.guard
    plate(ctx, ring(r, r, shape=lambda t: 0.72 + 0.28 * abs(math.cos(2.5 * (t - math.pi / 2))) ** 3))
