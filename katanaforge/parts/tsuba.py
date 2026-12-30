"""Guards. Each one is a flat 2D outline with holes, extruded and bevelled."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

from ..mesh import TAU, tube
from ..registry import part

X = -0.0095   # guard position along the sword


def plate(ctx, outline, holes=(), rim=True, mat="iron"):
    """Extrude `outline` [(width, height)] with `holes`, plus the blade slot.

    Use this to make your own guard. Points are metres around the blade.
    """
    curve = bpy.data.curves.new("tsuba", "CURVE")
    curve.dimensions, curve.fill_mode = "2D", "BOTH"
    curve.extrude, curve.bevel_depth, curve.bevel_resolution = 0.0019, 0.0011, 3
    slot = [(0.0045 * math.cos(t), 0.017 * math.sin(t)) for t in np.linspace(0, TAU, 28, endpoint=False)]
    for points in (outline, slot, *holes):
        s = curve.splines.new("POLY")
        s.points.add(len(points) - 1)
        s.use_cyclic_u = True
        for q, p in zip(s.points, points):
            q.co = (p[0], p[1], 0, 1)
    scene = bpy.context.scene.collection
    tmp = bpy.data.objects.new("tmp", curve)
    scene.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    bpy.data.curves.remove(curve)
    bm = bmesh.new()                      # weld the bevel seams so the guard is watertight
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Translation((X, 0, 0)) @ Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
    me.materials.clear()
    me.materials.append(ctx.mats[mat])
    for p in me.polygons:
        p.material_index, p.use_smooth = 0, abs(p.normal.x) < 0.999   # flat faces stay flat
    me.set_sharp_from_angle(angle=math.radians(35))
    ctx.col.objects.link(bpy.data.objects.new("tsuba", me))
    if rim:
        tube("tsuba_rim", [(X, y * 0.985, z * 0.985) for y, z in outline], 0.0026,
             ctx.mats["fitting"], ctx.col, closed=True)


def ring(rx, ry, n=160, shape=lambda t: 1.0, power=2.0):
    """A closed outline: ellipse, superellipse, or anything `shape(t)` makes."""
    def c(v):
        return math.copysign(abs(v) ** (2 / power), v)
    return [(rx * shape(t) * c(math.cos(t)), ry * shape(t) * c(math.sin(t)))
            for t in np.linspace(0, TAU, n, endpoint=False)]


@part("tsuba", "wind", "six wind-swept openings")
def wind(ctx):
    r = ctx.guard
    holes = []
    for k in range(6):
        a0 = TAU * k / 6 + 0.26
        outer, inner = [], []
        for i in range(15):
            u = i / 14
            a, mid = a0 + u * 0.8, r * (0.56 + 0.22 * u)
            th = r * 0.115 * math.sin(math.pi * min(1, u * 1.02 + 0.03)) ** 0.75 * (1 - 0.25 * u)
            outer.append(((mid + th) * math.cos(a), (mid + th) * math.sin(a)))
            inner.append(((mid - th) * math.cos(a), (mid - th) * math.sin(a)))
        holes.append(outer + inner[::-1])
    plate(ctx, ring(r * 0.93, r, shape=lambda t: 1 + 0.055 * math.cos(4 * t)), holes)


@part("tsuba", "maru", "plain round with two side openings")
def maru(ctx):
    r = ctx.guard
    holes = [[(s * r * 0.4 + r * 0.14 * math.cos(t), r * 0.3 * math.sin(t))
              for t in np.linspace(0, TAU, 40, endpoint=False)] for s in (-1, 1)]
    plate(ctx, ring(r * 0.95, r), holes)


@part("tsuba", "mokko", "four-lobed melon shape")
def mokko(ctx):
    r = ctx.guard
    plate(ctx, ring(r * 0.9, r, shape=lambda t: 0.86 + 0.14 * abs(math.cos(2 * t)) ** 0.5))


@part("tsuba", "kaku", "rounded square with corner openings")
def kaku(ctx):
    r = ctx.guard
    holes = [[(sy * r * 0.56 + r * 0.1 * math.cos(t), sz * r * 0.6 + r * 0.1 * math.sin(t))
              for t in np.linspace(0, TAU, 24, endpoint=False)] for sy in (-1, 1) for sz in (-1, 1)]
    plate(ctx, ring(r * 0.86, r * 0.92, power=4.5), holes)


@part("tsuba", "spoke", "wheel with eight open segments")
def spoke(ctx):
    r = ctx.guard
    holes = []
    for k in range(8):
        a0, a1 = TAU * k / 8 + 0.09, TAU * (k + 1) / 8 - 0.09
        arc = [(r * 0.76 * math.cos(a), r * 0.76 * math.sin(a)) for a in np.linspace(a0, a1, 10)]
        arc += [(r * 0.55 * math.cos(a), r * 0.55 * math.sin(a)) for a in np.linspace(a1 - 0.05, a0 + 0.05, 8)]
        holes.append(arc)
    plate(ctx, ring(r, r), holes)


def _slit(cy, cz, length, width, angle):
    """A leaf-shaped opening, pointed at both ends."""
    c, s = math.cos(angle), math.sin(angle)
    top = [((u - 0.5) * length, width / 2 * math.sin(math.pi * u)) for u in np.linspace(0, 1, 14)]
    bottom = [(x, -y) for x, y in top[-2:0:-1]]
    return [(cy + x * c - y * s, cz + x * s + y * c) for x, y in top + bottom]


@part("tsuba", "monsoon", "signature: slanting rain over two rolling waves")
def monsoon(ctx):
    r = ctx.guard
    lean = math.radians(62)
    holes = [_slit(y * r, z * r, ln * r, 0.085 * r, lean) for y, z, ln in (
        (-0.56, 0.30, 0.34), (-0.36, 0.55, 0.42), (-0.06, 0.66, 0.26),
        (0.40, 0.50, 0.44), (0.60, 0.22, 0.30), (0.34, 0.12, 0.20))]
    for base, amp in ((-0.45, 0.10), (-0.68, 0.07)):          # two wave-shaped openings
        span = 0.52 if base > -0.5 else 0.36
        ys = np.linspace(-span, span, 40)

        def crest(y, base=base, amp=amp, span=span):
            return base + amp * math.sin(y / span * math.pi * 1.5)

        def thick(y, span=span):
            return 0.055 * math.cos(y / span * math.pi / 2) ** 0.6 + 0.006

        upper = [(y * r, (crest(y) + thick(y)) * r) for y in ys]
        lower = [(y * r, (crest(y) - thick(y)) * r) for y in ys[::-1]]
        holes.append(upper + lower)
    plate(ctx, ring(r * 0.94, r, shape=lambda t: 1 + 0.022 * math.cos(10 * t)), holes)
