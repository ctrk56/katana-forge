"""Spacers, handle collar and pommel cap."""
import math

import numpy as np

from ..mesh import oval, sweep
from ..registry import part


def _washer(ctx, name, x0, scale):
    sweep(name, ctx.bow, [x0, x0 + 0.0004, x0 + 0.0016, x0 + 0.002],
          lambda x: oval(ctx.a * scale, ctx.b * scale), ctx.mats["fitting"], ctx.col, sharp=40)


@part("seppa", "pair", "one spacer each side of the guard")
def pair(ctx):
    _washer(ctx, "seppa_front", -0.0065, 1.12)
    _washer(ctx, "seppa_back", -0.0145, 1.12)


@part("fuchi", "banded", "handle collar with a metal band")
def banded(ctx):
    h0 = ctx.h0

    def body(x):
        q = (h0 - x) / 0.017
        s = 1.10 + 0.05 * math.exp(-((q - 0.12) / 0.09) ** 2) + 0.05 * math.exp(-((q - 0.88) / 0.09) ** 2)
        return oval(ctx.a * s, ctx.b * s)

    sweep("fuchi", ctx.bow, np.linspace(h0, h0 - 0.017, 18), body, ctx.mats["iron"], ctx.col)
    sweep("fuchi_band", ctx.bow, np.linspace(h0 - 0.0165, h0 - 0.0125, 6),
          lambda x: oval(ctx.a * 1.16, ctx.b * 1.16), ctx.mats["fitting"], ctx.col, sharp=40)


def _cap(ctx, roundness):
    h1 = ctx.h1

    def body(x):
        q = (x - h1) / 0.021
        s = 1.13 * max(0.0, 1 - (1 - min(1, q * 1.7)) ** 2.4) ** roundness * (0.72 + 0.28 * min(1, q * 2.2))
        return oval(max(ctx.a * s, 0.001), max(ctx.b * s, 0.001))

    sweep("kashira", ctx.bow, np.linspace(h1 - 0.001, h1 + 0.02, 20)[1:], body, ctx.mats["iron"], ctx.col)
    sweep("kashira_band", ctx.bow, np.linspace(h1 + 0.0165, h1 + 0.021, 6),
          lambda x: oval(ctx.a * 1.17, ctx.b * 1.17), ctx.mats["fitting"], ctx.col, sharp=40)


@part("kashira", "dome", "rounded pommel cap")
def dome(ctx):
    _cap(ctx, 0.5)


@part("kashira", "flat", "squared-off pommel cap")
def flat(ctx):
    _cap(ctx, 0.12)
