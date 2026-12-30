"""Blade (with its tang) and habaki."""
import math

import numpy as np

from ..mesh import bore, loft, make, oval, sweep
from ..registry import part

KISSAKI = {"ko": 0.95, "chu": 1.35, "o": 2.6}   # tip length as a multiple of width


def _blade(ctx, flat):
    """`flat=False` has a ridge line (shinogi). `flat=True` is wedge shaped."""
    bow, length, width = ctx.bow, ctx.length, ctx.width
    back = 0.44 * width
    tip_len = width * KISSAKI[ctx.spec["kissaki"]]
    start = length - tip_len
    xs = np.concatenate([np.linspace(-0.004, start, 120),
                         start + tip_len * np.linspace(0.02, 1, 40) ** 0.8])
    rings, v, u = [], [], []
    for x in xs:
        taper = 1 - 0.26 * max(0, x) / length
        t = max(0, (x - start) / tip_len)
        spine = -back * taper
        edge = spine + width * taper * max(0.004, 1 - t ** 1.9) ** 0.62
        ridge = spine + (edge - spine) * 0.33
        thick = 0.0036 * taper * (1 - 0.75 * t ** 3)
        # fuller: a groove in the flat between spine and ridge, fading at both ends
        fade = min(1, max(0, (x - 0.035) / 0.03)) * min(1, max(0, (start - 0.02 - x) / 0.05))
        depth = 0.55 * fade if ctx.spec["bohi"] else 0.0
        side = [(0, spine - 0.0011 * (1 - t)), (thick * 0.8, spine)]
        for q in np.linspace(0.1, 0.9, 9):
            groove = math.sin(math.pi * min(1, max(0, (q - 0.2) / 0.6)))
            body = thick * (0.8 + 0.2 * q) if not flat else thick * (1 - 0.18 * q)
            side.append((body * (1 - depth * groove), spine + (ridge - spine) * q))
        side.append((thick if not flat else thick * 0.8, ridge))
        for q in (0.2, 0.4, 0.6, 0.8):
            body = thick * (1 - q) ** 0.9 if not flat else thick * 0.8 * (1 - q)
            side.append((body, ridge + (edge - ridge) * q))
        side.append((0, edge))
        section = side + [(-y, z) for y, z in side[-2:0:-1]]
        rings.append([bow.point(x, y, z) for y, z in section])
        v += [1 - (z - spine) / max(edge - spine, 1e-5) for _, z in section]
        u += [x] * len(section)
    verts, faces = loft(rings)
    obj = make("blade", verts, faces, ctx.mats["steel"], ctx.col, smooth=False, attrs={"v": v, "u": u})
    uv = obj.data.uv_layers.new(name="blade")
    for loop in obj.data.loops:
        uv.data[loop.index].uv = (u[loop.vertex_index] / length, v[loop.vertex_index])

    # tang (nakago): the part of the blade hidden inside the handle, with its peg hole
    end = ctx.h0 - ctx.handle * 0.68

    def tang(x):
        s = 1 - 0.3 * (-0.004 - x) / (-0.004 - end)
        return [(y, z + 0.06 * width) for y, z in oval(0.0031 * s, width * 0.4 * s, 24, 5)]

    obj = sweep("blade_tang", bow, np.linspace(-0.004, end, 30), tang, ctx.mats["iron"], ctx.col, sharp=40)
    bore(obj, bow, ctx.peg, 0.0034, ctx.mats["iron"], ctx.col)


@part("blade", "shinogi", "ridged blade, the classic katana cross-section")
def shinogi(ctx):
    _blade(ctx, flat=False)


@part("blade", "hira", "flat wedge blade with no ridge, common on short swords")
def hira(ctx):
    _blade(ctx, flat=True)


def _collar(ctx, y, z):
    """Collar section, centred on the blade (which sits a little toward the edge of the sword's centre line)."""
    return [(a, b + 0.06 * ctx.width) for a, b in oval(y, z, 24, 3.2)]


@part("habaki", "plain", "blade collar")
def habaki(ctx):
    half = ctx.width * 0.545
    sweep("habaki", ctx.bow, np.linspace(-0.004, 0.030, 8),
          lambda x: _collar(ctx, 0.0052 - 0.02 * max(0, x - 0.02), half - 0.02 * max(0, x - 0.02)),
          ctx.mats["fitting"], ctx.col, sharp=40)


@part("habaki", "double", "two-step collar")
def habaki_double(ctx):
    half = ctx.width * 0.55
    for i, (x0, x1, s) in enumerate(((-0.004, 0.016, 1.06), (0.016, 0.034, 0.97))):
        sweep(f"habaki_{i}", ctx.bow, np.linspace(x0, x1, 4),
              lambda x: _collar(ctx, 0.0052 * s, half * s), ctx.mats["fitting"], ctx.col, sharp=40)
