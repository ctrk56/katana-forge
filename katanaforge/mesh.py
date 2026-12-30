"""Geometry helpers. The sword lies along +X (tip) and curves down in Z."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

TAU = 2 * math.pi


class Bow:
    """The shared curve every part follows: z = -k * x^2."""

    def __init__(self, k):
        self.k = k

    def point(self, x, y, n):
        """Position `x` along the curve, `y` sideways, `n` off the curve."""
        centre = Vector((x, 0, -self.k * x * x))
        tangent = Vector((1, 0, -2 * self.k * x)).normalized()
        normal = Vector((-tangent.z, 0, tangent.x))
        return centre + Vector((0, y, 0)) + normal * n


def make(name, verts, faces, mat, col, smooth=True, attrs=None, sharp=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in verts], [], [tuple(int(i) for i in f) for f in faces])
    me.validate()
    for key, data in (attrs or {}).items():
        me.attributes.new(key, "FLOAT", "POINT").data.foreach_set("value", np.asarray(data, np.float32))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if sharp:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


def bore(obj, bow, x, radius, mat, col, half=0.03):
    """Drill a round hole sideways (along Y) through `obj` at `x` on the curve."""
    rings = [[bow.point(x + radius * math.cos(t), y, radius * math.sin(t))
              for t in np.linspace(0, TAU, 24, endpoint=False)] for y in (-half, half)]
    verts, faces = loft(rings)
    cutter = make(obj.name + "_drill", verts, faces, mat, col, smooth=False)
    mod = obj.modifiers.new("Bore", "BOOLEAN")
    mod.object, mod.operation, mod.solver, mod.material_mode = cutter, "DIFFERENCE", "EXACT", "TRANSFER"
    drilled = bpy.data.meshes.new_from_object(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old, spare = obj.data, cutter.data
    obj.modifiers.remove(mod)
    obj.data = drilled
    bpy.data.objects.remove(cutter)
    bpy.data.meshes.remove(spare)
    bpy.data.meshes.remove(old)


def loft(rings, cap=True, closed=False):
    """Join equal-sized rings of points into a surface."""
    n, m = len(rings[0]), len(rings)
    verts = [p for ring in rings for p in ring]
    faces = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % m) * n + (j + 1) % n, ((i + 1) % m) * n + j)
             for i in range(m if closed else m - 1) for j in range(n)]
    if cap and not closed:
        faces += [tuple(range(n)), tuple(range((m - 1) * n, m * n))]
    return verts, faces


def sweep(name, bow, xs, section, mat, col, **kw):
    """Extrude a cross-section `section(x) -> [(y, z)]` along the curve."""
    verts, faces = loft([[bow.point(x, y, z) for y, z in section(x)] for x in xs])
    return make(name, verts, faces, mat, col, **kw)


def oval(a, b, n=40, p=2.3):
    """Superellipse with half-width `a` and half-height `b`."""
    return [(a * np.sign(math.cos(t)) * abs(math.cos(t)) ** (2 / p),
             b * np.sign(math.sin(t)) * abs(math.sin(t)) ** (2 / p))
            for t in np.linspace(0, TAU, n, endpoint=False)]


def tube_data(points, radius, closed=False, n=10):
    """Vertices, faces and cord attributes of a round cord through `points`."""
    pts = [Vector(p) for p in points]
    rings, u, w, run, up = [], [], [], 0.0, None
    last = len(pts) - 1
    for i, p in enumerate(pts):
        ahead = pts[(i + 1) % len(pts)] if closed or i < last else p
        behind = pts[i - 1] if closed or i > 0 else p
        t = (ahead - behind).normalized()
        if up is None:
            up = t.orthogonal().normalized()
        up = (up - t * up.dot(t)).normalized()
        side = t.cross(up)
        if i:
            run += (p - pts[i - 1]).length
        r = radius(i / last) if callable(radius) else radius
        angles = [TAU * j / n for j in range(n)]
        rings.append([p + (up * math.cos(a) + side * math.sin(a)) * r for a in angles])
        u += [run * 130] * n
        w += [math.cos(a) * 0.6 for a in angles]
    verts, faces = loft(rings, closed=closed)
    return verts, faces, {"u": u, "w": w}


def tube(name, points, radius, mat, col, closed=False, n=10):
    verts, faces, attrs = tube_data(points, radius, closed, n)
    return make(name, verts, faces, mat, col, attrs=attrs)


def spline(points, n=14):
    """Catmull-Rom curve through the control points."""
    pts = [Vector(p) for p in points]
    out = []
    for i in range(len(pts) - 1):
        a, b = pts[max(i - 1, 0)], pts[i]
        c, d = pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for k in range(n):
            t = k / n
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                              + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [pts[-1]]
