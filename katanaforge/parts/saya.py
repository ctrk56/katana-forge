"""Scabbard, its knob and its cord."""
import math

import numpy as np
from mathutils import Vector

from ..mesh import TAU, make, oval, spline, sweep, tube, tube_data
from ..registry import part


def _size(ctx):
    """Half-thickness, half-height, length: the scabbard grows with the blade."""
    s = max(1.0, ctx.width / 0.031)
    return 0.0128, 0.0195 * s, ctx.length + 0.018


def _shrink(ctx, x):
    return 1 - 0.13 * x / _size(ctx)[2]


def _body(ctx):
    a, b, end = _size(ctx)

    def section(x):
        e = max(0, (x - (end - 0.014)) / 0.014)
        s = _shrink(ctx, x) * (1 - e ** 2.6 * 0.75)
        return oval(a * s, b * s)

    xs = np.concatenate([np.linspace(0, end - 0.015, 100), np.linspace(end - 0.014, end, 14)])
    sweep("saya_body", ctx.bow, xs, section, ctx.mats["lacquer"], ctx.col)

    def band(name, x0, x1, mat, scale):
        def ringed(x):
            s = scale * _shrink(ctx, x) * (1 + 0.03 * math.sin(math.pi * (x - x0) / (x1 - x0)))
            return [(y * s, z * s) for y, z in oval(a, b)]
        sweep(name, ctx.bow, np.linspace(x0, x1, 8), ringed, ctx.mats[mat], ctx.col, sharp=40)

    mark = 0.205 * ctx.length / 0.72
    band("saya_mouth", -0.001, 0.012, "iron", 1.10)
    band("saya_mouth_trim", 0.0125, 0.0155, "fitting", 1.12)
    band("saya_band", mark, mark + 0.012, "accent", 1.07)
    band("saya_band_top", mark - 0.004, mark, "fitting", 1.09)
    band("saya_band_low", mark + 0.012, mark + 0.016, "fitting", 1.09)
    band("saya_tip_trim", end - 0.085, end - 0.081, "fitting", 1.12)

    def tip(x):
        return [(p * 1.09 + math.copysign(0.0006, p), q * 1.09) for p, q in section(min(x, end))]

    xs = np.concatenate([np.linspace(end - 0.081, end - 0.014, 14), np.linspace(end - 0.013, end + 0.0015, 12)])
    sweep("saya_tip", ctx.bow, xs, tip, ctx.mats["iron"], ctx.col)


@part("saya", "wind", "lacquered, with inlaid wind lines")
def wind(ctx):
    _body(ctx)
    a, b, _ = _size(ctx)
    for i in range(3):
        x0 = ctx.length * (0.42 + 0.11 * i)
        pts = []
        for t in np.linspace(0, 1, 60):
            x = x0 + ctx.length * 0.2 * t
            z = 0.0085 * math.sin(t * TAU * 0.9 + i * 1.9) * (1 - 0.3 * t) + 0.002 * (i - 1)
            s = _shrink(ctx, x)
            y = -a * s * max(0, 1 - abs(z / (b * s)) ** 2.3) ** (1 / 2.3)
            pts.append(ctx.bow.point(x, y - 0.0001, z))
        tube(f"saya_inlay{i}", pts, lambda t: 0.0002 + 0.001 * math.sin(math.pi * t) ** 0.7,
             ctx.mats["fitting"], ctx.col, n=6)


@part("saya", "plain", "lacquered, no inlay")
def plain(ctx):
    _body(ctx)


def _knob_x(ctx):
    return 0.075 * ctx.length / 0.72 + 0.01


@part("kurikata", "horn", "the knob the cord ties through")
def kurikata(ctx):
    a, _, _ = _size(ctx)
    kx = _knob_x(ctx)

    def section(x):
        h = max(0.05, 1 - ((x - kx) / 0.0135) ** 2) ** 0.5
        return [(-a * 0.93 - 0.005 + 0.0058 * math.cos(t) * h, 0.0065 * math.sin(t) * h)
                for t in np.linspace(0, TAU, 18, endpoint=False)]

    sweep("kurikata", ctx.bow, np.linspace(kx - 0.013, kx + 0.013, 16), section, ctx.mats["iron"], ctx.col)


def _coils(ctx):
    a, b, _ = _size(ctx)
    base = _knob_x(ctx) + 0.032
    for j, dx in enumerate((-0.009, -0.004, 0.001, 0.006, 0.011)):
        x0 = base + dx
        s = _shrink(ctx, x0)
        pts = [ctx.bow.point(x0 + 0.0022 * math.sin(t),
                             (a * s + 0.0022) * np.sign(math.cos(t)) * abs(math.cos(t)) ** 0.87,
                             (b * s + 0.0022) * np.sign(math.sin(t)) * abs(math.sin(t)) ** 0.87)
               for t in np.linspace(0, TAU, 44, endpoint=False)]
        tube(f"sageo_coil{j}", pts, 0.0025, ctx.mats["sageo"], ctx.col, closed=True)


@part("sageo", "coil", "cord wound round the scabbard, no hanging ends")
def coil(ctx):
    _coils(ctx)


@part("sageo", "bow", "coil plus a tied bow with beads and tassels")
def bow_knot(ctx):
    _coils(ctx)
    a, _, _ = _size(ctx)
    kx, mat, col = _knob_x(ctx), ctx.mats["sageo"], ctx.col
    pk = ctx.bow.point(kx, -a - 0.0095, 0)
    tube("sageo_link", spline([pk + Vector((0, 0, 0.004)), pk + Vector((0.01, -0.004, 0.005)),
                               ctx.bow.point(kx + 0.022, -a - 0.005, 0.002)]), 0.0024, mat, col)
    base = ctx.bow.point(kx + 0.034, -a - 0.004, -0.004)
    down = Vector((-0.1, 0, -1)).normalized()
    side = down.cross(Vector((0, 1, 0))).normalized()
    front = Vector((0, -1, 0))

    def q(u, d, f=0.0):
        return base + (side * u + down * d + front * f) * 0.030

    rng = np.random.default_rng([int(ctx.spec["seed"]), 5])
    for n, sg in enumerate((1, -1)):
        tube(f"sageo_loop{n}", spline([q(0, 0, 0.2), q(sg * 0.55, -0.28, 0.35), q(sg * 1.15, 0.05, 0.2),
                                       q(sg * 1.05, 0.55, 0.1), q(sg * 0.45, 0.38, 0.25), q(0, 0.08, 0.3)]),
             0.0024, mat, col)
        tail = [q(0, 0.1, 0.2), q(sg * 0.18, 0.7, 0.25), q(sg * 0.34, 1.4, 0.1),
                q(sg * 0.25, 2.2 + 0.35 * (sg > 0), 0.1), q(sg * 0.42, 2.9 + 0.5 * (sg > 0), 0.05)]
        tube(f"sageo_tail{n}", spline(tail), 0.0024, mat, col)
        end = tail[-1]
        tube(f"sageo_bead{n}", [end + down * (i / 8 * 0.011 - 0.002) for i in range(9)],
             lambda t: 0.001 + 0.0042 * math.sin(math.pi * max(0.02, min(0.98, t))) ** 0.6,
             ctx.mats["fitting"], col)
        verts, faces, attrs = [], [], {"u": [], "w": []}
        for _ in range(120):                      # tassel threads, merged into one mesh
            ang, spread = rng.uniform(0, TAU), rng.uniform(0.15, 1) ** 0.5
            w1, w2 = rng.normal(0, 0.0011, 2)
            ln = rng.uniform(0.034, 0.039)
            off = side * math.cos(ang) + front * math.sin(ang)
            pts = [end + down * (0.0065 + ln * t) + off * spread * (0.0024 + 0.0036 * t ** 0.7)
                   + side * w1 * t * t + front * w2 * t * t for t in np.linspace(0, 1, 6)]
            v, f, at = tube_data(pts, 0.00042, n=5)
            faces += [tuple(i + len(verts) for i in face) for face in f]
            verts += v
            for key in attrs:
                attrs[key] += at[key]
        make(f"sageo_tassel{n}", verts, faces, mat, col, attrs=attrs)
    for n, (u, d) in enumerate(((-0.16, 0.12), (0.16, 0.12), (0, -0.06))):
        tube(f"sageo_knot{n}", spline([q(u - 0.17, d - 0.12, 0.3), q(u, d, 0.62),
                                       q(u + 0.17, d + 0.13, 0.3)], 8), 0.003, mat, col)


@part("saya", "rain", "signature: lacquer with inlaid slanting rain")
def rain(ctx):
    _body(ctx)
    a, b, _ = _size(ctx)
    rng = np.random.default_rng([int(ctx.spec["seed"]), 21])
    start, stop = ctx.length * 0.33, ctx.length * 0.84
    for i, x0 in enumerate(np.linspace(start, stop, 19)):
        x0 += rng.uniform(-0.006, 0.006)
        z0 = rng.uniform(-0.006, 0.011) * b / 0.0195
        run = rng.uniform(0.011, 0.022)
        pts = []
        for t in np.linspace(0, 1, 12):
            x = x0 + run * t
            z = z0 - run * 0.42 * t
            s = _shrink(ctx, x)
            y = -a * s * max(0, 1 - abs(z / (b * s)) ** 2.3) ** (1 / 2.3)
            pts.append(ctx.bow.point(x, y - 0.0001, z))
        thick = rng.uniform(0.0011, 0.0017)
        tube(f"saya_rain{i}", pts, lambda t, w=thick: 0.00008 + w * t ** 1.4 * math.sin(math.pi * min(t, 0.97)) ** 0.4,
             ctx.mats["fitting"], ctx.col, n=6)
