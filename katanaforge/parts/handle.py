"""Handle core, ray skin, cord wrap, ornaments and peg."""
import math

import numpy as np
from mathutils import Vector

from ..mesh import TAU, bore, loft, make, oval, sweep, tube
from ..registry import part


@part("tsuka", "samegawa", "wooden core covered in ray skin")
def samegawa(ctx):
    mouth_x, butt_x = ctx.h0 - 0.012, ctx.h1 + 0.008       # h0 is the guard end, h1 the pommel
    skin = (mouth_x - 0.010, butt_x + 0.008)

    def core(name, x0, x1, n, scale, mat):
        return sweep(name, ctx.bow, np.linspace(x0, x1, n),
              lambda x: oval(ctx.a * ctx.waist(x) * scale, ctx.b * ctx.waist(x) * scale), ctx.mats[mat], ctx.col, sharp=40)

    # honoki wood shows where the two collars seat; the ray skin stops short of them
    body = core("tsuka", *skin, 40, 1.0, "same")
    bore(body, ctx.bow, ctx.peg, 0.0034, ctx.mats["iron"], ctx.col)      # mekugi-ana, the peg hole
    core("tsuka_mouth", mouth_x, skin[0], 4, 0.95, "bamboo")
    core("tsuka_butt", skin[1], butt_x, 4, 0.95, "bamboo")

    def dot(name, centre, ax, ay, az, mat):                 # a flat dome or disc
        rings = [[centre + ax * (math.cos(t) * r) + ay * (math.sin(t) * r) + az * h
                  for t in np.linspace(0, TAU, 14, endpoint=False)]
                 for r, h in ((1.0, 0.0), (0.82, 0.55), (0.45, 0.9), (0.06, 1.0))]
        verts, faces = loft(rings)
        make(name, verts, faces, ctx.mats[mat], ctx.col)

    # the tang slot at the mouth
    mouth = ctx.bow.point(mouth_x, 0, 0)
    dot("tsuka_slot", mouth, Vector((0, 0.0032, 0)), Vector((0, 0, ctx.b * 0.62)), Vector((0.0003, 0, 0)), "iron")
    # oyatsubu, the large "emperor" nodule, with its smaller companions along the spine of the skin
    for n, (along, size) in enumerate(((0.050, 0.0031), (0.058, 0.0019), (0.064, 0.0015), (0.043, 0.0016))):
        x = ctx.h1 + along
        centre = ctx.bow.point(x, -ctx.a * ctx.waist(x) + 0.0001, 0)
        dot(f"tsuka_node_{n}", centre, Vector((size, 0, 0)), Vector((0, 0, size)), Vector((0, -size * 0.35, 0)), "same")


def _span(ctx):
    return ctx.h0 - 0.017, ctx.h1 + 0.0205


def _cord(ctx, name, hand, turns, width, weave):
    """One flat cord spiralling round the handle. `weave` lifts alternate crossings."""
    s0, s1 = _span(ctx)
    steps, across = turns * 120, 17
    rows, u, w = [], [], []
    rng = np.random.default_rng([int(ctx.spec["seed"]), hand + 2])
    knots = turns * 4 + 2
    wobble = rng.normal(0, 1, (3, knots))        # hand-tied: slack, width and spacing vary
    for i in range(steps + 1):
        ph = TAU * turns * i / steps
        x = s0 - (s0 - s1) * i / steps
        slack, fat, slip = (np.interp(i / steps * (knots - 1), np.arange(knots), row) for row in wobble)
        cross = abs(math.cos(ph)) ** 14 if weave else 0.0
        over = 1 if (int(round(ph / math.pi)) % 2 == 0) == (hand == 1) else -0.15
        lift = 0.0012 + 0.00135 * cross * over + 0.00012 * slack
        row = []
        for j in range(across):
            q = (j / (across - 1) - 0.5) * 2
            half = width * (1 - 0.46 * cross) * (1 + 0.045 * fat)
            th, r = hand * ph, ctx.waist(x)
            y = ctx.a * r * np.sign(math.cos(th)) * abs(math.cos(th)) ** 0.87
            z = ctx.b * r * np.sign(math.sin(th)) * abs(math.sin(th)) ** 0.87
            out = Vector((y / ctx.a ** 2, z / ctx.b ** 2)).normalized()
            ribs = 0.00022 * math.cos(q * math.pi * 3) * (1 - cross)    # flat braid has raised ribs
            twist = 0.0013 * cross * q * hand * (1 if over > 0 else 0.3)   # the cord turns as it crosses
            d = lift + 0.00045 * (1 - q ** 4) + 0.0009 * cross * (1 - q * q) + ribs + twist
            row.append(ctx.bow.point(x + q * half * 0.93 + 0.00035 * slip, y + out.x * d, z + out.y * d))
            u.append(ph * 1.15)
            w.append(q)
        rows.append(row)
    verts = [p for row in rows for p in row]
    faces = [(i * across + j, i * across + j + 1, (i + 1) * across + j + 1, (i + 1) * across + j)
             for i in range(steps) for j in range(across - 1)]
    obj = make(name, verts, faces, ctx.mats["ito"], ctx.col, attrs={"u": u, "w": w})
    mod = obj.modifiers.new("Thick", "SOLIDIFY")
    mod.thickness, mod.offset = 0.0012, -1


def _turns(ctx, pitch):
    s0, s1 = _span(ctx)
    return max(2, round((s0 - s1) / pitch))


@part("ito", "hineri", "crossed wrap with diamond windows")
def hineri(ctx):
    for hand in (1, -1):
        _cord(ctx, f"ito_{'a' if hand > 0 else 'b'}", hand, _turns(ctx, 0.0192), 0.0056, True)


@part("ito", "katate", "single tight spiral, a field wrap")
def katate(ctx):
    pitch = 0.0105
    _cord(ctx, "ito", 1, _turns(ctx, pitch), pitch * 0.52, False)


def _menuki_x(ctx, side):
    s0, s1 = _span(ctx)
    return (s0 + s1) / 2 + side * min(0.018, ctx.handle * 0.1)


@part("menuki", "feather", "two crossed feathers on each side")
def feather(ctx):
    for side in (1, -1):
        cx = _menuki_x(ctx, side)
        for g in (1, -1):
            pts = []
            for t in np.linspace(0, 1, 24):
                x = cx + (t - 0.5) * 0.034
                z = g * (0.0062 * (t - 0.42) + 0.0022 * math.sin(math.pi * t))
                y = side * (ctx.a * ctx.waist(x) + 0.0017 + 0.0008 * (g > 0))
                pts.append(ctx.bow.point(x, y, z))
            tube(f"menuki_{'l' if side > 0 else 'r'}{'u' if g > 0 else 'd'}", pts,
                 lambda t: 0.0003 + 0.0024 * math.sin(math.pi * t ** 0.7) ** 0.9,
                 ctx.mats["fitting"], ctx.col)


@part("menuki", "mon", "round crest badge")
def mon(ctx):
    for side in (1, -1):
        cx = _menuki_x(ctx, side)
        y0 = side * (ctx.a * ctx.waist(cx) + 0.0016)

        def disc(r, y):
            return [ctx.bow.point(cx + r * math.cos(t), y, r * math.sin(t))
                    for t in np.linspace(0, TAU, 40, endpoint=False)]

        verts, faces = loft([disc(0.0085, y0), disc(0.0085, y0 + side * 0.0012),
                             disc(0.006, y0 + side * 0.0022)])
        make(f"menuki_{side}", verts, faces, ctx.mats["fitting"], ctx.col, sharp=40)
        tube(f"menuki_ring_{side}", disc(0.0042, y0 + side * 0.0024), 0.0008,
             ctx.mats["iron"], ctx.col, closed=True)


@part("mekugi", "bamboo", "the peg that holds the blade in the handle")
def mekugi(ctx):
    x = ctx.peg
    reach = ctx.a * ctx.waist(x) + 0.0012
    rings = [[ctx.bow.point(x + r * math.cos(t), y, r * math.sin(t))
              for t in np.linspace(0, TAU, 20, endpoint=False)]
             for y, r in ((-reach, 0.0032), (0, 0.0029), (reach, 0.0026))]
    verts, faces = loft(rings)
    make("mekugi", verts, faces, ctx.mats["bamboo"], ctx.col, sharp=40)


@part("menuki", "drop", "signature: three falling raindrops on each side")
def drop(ctx):
    for side in (1, -1):
        cx = _menuki_x(ctx, side)
        for n, (dx, dz, size) in enumerate(((-0.012, 0.0035, 0.0085), (0.001, -0.001, 0.012),
                                            (0.014, -0.0045, 0.0068))):
            pts = []
            for t in np.linspace(0, 1, 20):              # falls toward the pommel
                x = cx + dx + (t - 0.5) * size
                z = dz + (t - 0.5) * size * 0.55
                y = side * (ctx.a * ctx.waist(x) - 0.0007)
                pts.append(ctx.bow.point(x, y, z))
            tube(f"menuki_{'l' if side > 0 else 'r'}{n}", pts,
                 lambda t, s=size: 0.0002 + s * 0.17 * math.sin(math.pi * min(1, (1 - t) ** 0.55)) ** 0.8,
                 ctx.mats["fitting"], ctx.col)
