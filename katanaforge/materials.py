"""Procedural Cycles materials.

Each material also stores a flat colour, metalness and roughness. glTF cannot
carry procedural nodes, so the exporter swaps to these flat values.
"""
import math
import random

import bpy


def linear(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


SHIFT = [0.0, 0.0, 0.0]     # texture offset in metres, set from the seed


class Nodes:
    """Tiny helper so a node tree reads like maths."""

    def __init__(self, name, color, metal, rough):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.tree = self.mat.node_tree
        self.tree.nodes.clear()
        self.out = self.tree.nodes.new("ShaderNodeOutputMaterial")
        self.mat["flat"] = [*color, metal, rough]
        self.mat.diffuse_color = (*color, 1)

    def node(self, kind, inputs=None, **props):
        x = self.tree.nodes.new("ShaderNode" + kind)
        for key, value in props.items():
            setattr(x, key, value)
        for key, value in (inputs or {}).items():
            self.set(x, key, value)
        return x

    def set(self, node, key, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, node.inputs[key])
        else:
            node.inputs[key].default_value = value

    def math(self, op, a, b=0.0):
        return self.node("Math", {0: a, 1: b}, operation=op).outputs[0]

    def mix(self, factor, a, b):
        x = self.node("Mix", data_type="RGBA")
        self.set(x, 0, factor)
        self.set(x, 6, (*a, 1) if isinstance(a, tuple) and len(a) == 3 else a)
        self.set(x, 7, (*b, 1) if isinstance(b, tuple) and len(b) == 3 else b)
        return x.outputs[2]

    def attr(self, name):
        return self.node("Attribute", attribute_name=name).outputs["Fac"]

    def coords(self, scale=(1, 1, 1), rotation=(0, 0, 0)):
        obj = self.node("TexCoord").outputs["Object"]
        moved = self.node("VectorMath", {0: obj, 1: tuple(SHIFT)}, operation="ADD").outputs[0]
        return self.node("Mapping", {"Vector": moved, "Scale": scale, "Rotation": rotation}).outputs[0]

    def noise(self, vector, scale, detail=5.0, rough=0.6):
        return self.node("TexNoise", {"Vector": vector, "Scale": scale, "Detail": detail,
                                      "Roughness": rough}).outputs[0]

    def remap(self, value, a, b, c, d):
        return self.node("MapRange", {0: value, 1: a, 2: b, 3: c, 4: d}).outputs[0]

    def bump(self, height, strength, distance, normal=None):
        x = self.node("Bump", {"Height": height, "Strength": strength, "Distance": distance})
        if normal:
            self.set(x, "Normal", normal)
        return x.outputs[0]

    def scratches(self, scale, rotation=(0.3, 0.2, 0.5)):
        v = self.coords((scale * 0.03, scale, scale), rotation)
        return self.remap(self.noise(v, 1.0, 3.0), 0.64, 0.74, 0, 1)

    def edge(self):
        g = self.node("NewGeometry").outputs["Pointiness"]
        return self.remap(g, 0.505, 0.56, 0, 1)

    def finish(self, **inputs):
        names = dict(col="Base Color", rough="Roughness", metal="Metallic", nor="Normal",
                     coat="Coat Weight", cr="Coat Roughness", sheen="Sheen Weight",
                     sr="Sheen Roughness", spec="Specular IOR Level")
        x = self.node("BsdfPrincipled", {names[k]: v for k, v in inputs.items()})
        self.tree.links.new(x.outputs[0], self.out.inputs[0])
        return self.mat


def _cavity(m):
    """1 in creases and contact areas, 0 on open surfaces."""
    ao = m.node("AmbientOcclusion", {"Distance": 0.004}, samples=8).outputs["AO"]
    return m.remap(ao, 0.45, 0.95, 1, 0)


def fitting(color):
    """Brass, gold, silver or copper: whatever colour you give it."""
    m = Nodes("Fitting metal", color, 1.0, 0.3)
    v = m.coords()
    broad, blotch, fine = m.noise(v, 140.0), m.noise(v, 320.0, 8.0, 0.7), m.noise(v, 900.0, 3.0)
    scratch = m.math("MAXIMUM", m.scratches(1500.0), m.scratches(2600.0, (1.2, 0.7, 2.1)))
    tarnish = (color[0] * 0.2, color[1] * 0.18, color[2] * 0.17)
    patina = m.math("MAXIMUM", m.remap(broad, 0.38, 0.62, 0, 0.9), m.remap(blotch, 0.5, 0.68, 0, 0.85))
    patina = m.math("MAXIMUM", patina, _cavity(m))
    col = m.mix(patina, color, tarnish)
    col = m.mix(m.math("MULTIPLY", scratch, 0.5), col, tuple(min(1, c * 1.35) for c in color))
    rough = m.math("ADD", m.remap(broad, 0.3, 0.7, 0.26, 0.5), m.math("MULTIPLY", patina, 0.25))
    rough = m.math("ADD", rough, m.math("MULTIPLY", scratch, -0.1))
    normal = m.bump(m.math("ADD", fine, m.math("MULTIPLY", scratch, -0.9)), 0.35, 0.0002)
    return m.finish(col=col, metal=1.0, rough=rough, nor=normal)


def iron(color):
    m = Nodes("Forged iron", color, 0.9, 0.45)
    v = m.coords()
    big = m.noise(v, 95.0, 6.0)
    hammer = m.node("TexVoronoi", {"Vector": v, "Scale": 240.0}, feature="SMOOTH_F1").outputs[0]
    fine = m.noise(v, 1400.0, 5.0, 0.7)
    rust = (min(1, color[0] * 3.2 + 0.02), color[1] * 2.0 + 0.008, color[2] * 1.3)
    col = m.mix(m.remap(m.noise(v, 260.0, 8.0, 0.75), 0.47, 0.66, 0, 1), color, rust)
    col = m.mix(_cavity(m), col, tuple(c * 0.35 for c in color))
    worn = tuple(min(1, c * 9) for c in color)
    col = m.mix(m.math("MAXIMUM", m.math("MULTIPLY", m.edge(), 0.8),
                       m.math("MULTIPLY", m.scratches(2000.0), 0.45)), col, worn)
    normal = m.bump(fine, 0.5, 0.00025, m.bump(hammer, 0.55, 0.0011))
    return m.finish(col=col, metal=0.9, rough=m.remap(big, 0.3, 0.7, 0.28, 0.56), nor=normal)


def braid(color, name="Silk braid"):
    """Woven silk cord. Needs the point attributes `u` (along) and `w` (across)."""
    m = Nodes(name, color, 0.0, 0.55)
    u, w, v = m.attr("u"), m.attr("w"), m.coords()

    def threads(direction, freq):
        z = m.math("ADD", u, m.math("MULTIPLY", w, direction))
        return m.math("ABSOLUTE", m.math("SINE", m.math("MULTIPLY", z, freq)))

    # two families of fine threads, taking turns on top like a real braid
    side = m.math("GREATER_THAN", m.math("SINE", m.math("MULTIPLY", w, math.pi * 5)), 0.0)
    a, b = threads(1.1, 46.0), threads(-1.1, 46.0)
    weave = m.math("ADD", m.math("MULTIPLY", a, side), m.math("MULTIPLY", b, m.math("SUBTRACT", 1.0, side)))
    fibre = m.noise(v, 6500.0, 2.0)
    col = m.mix(m.remap(m.noise(v, 110.0, 6.0), 0.35, 0.7, 0, 1), color, tuple(c * 0.62 for c in color))
    col = m.mix(m.remap(weave, 0.0, 0.5, 0.6, 0), col, tuple(c * 0.2 for c in color))
    col = m.mix(m.math("MULTIPLY", fibre, 0.3), col, tuple(min(1, c * 2.1 + 0.008) for c in color))
    handled = m.math("MULTIPLY", m.remap(m.noise(v, 45.0, 6.0), 0.48, 0.68, 0, 1),
                     m.remap(m.math("ABSOLUTE", w), 0.2, 1.0, 0.8, 0))
    col = m.mix(handled, col, tuple(min(1, c * 0.75 + 0.022) for c in color))
    height = m.math("ADD", m.math("POWER", weave, 0.5), m.math("MULTIPLY", fibre, 0.55))
    return m.finish(col=col, rough=m.remap(handled, 0, 1, 0.6, 0.4), sheen=0.25, sr=0.3, spec=0.4,
                    nor=m.bump(height, 0.75, 0.00022))


def rayskin(color):
    m = Nodes("Ray skin", color, 0.0, 0.36)
    v = m.coords()

    def nodules(scale):
        cell = m.node("TexVoronoi", {"Vector": v, "Scale": scale, "Randomness": 0.85},
                      feature="F1").outputs[0]
        return m.math("SQRT", m.math("MAXIMUM", 0.0, m.math(
            "SUBTRACT", 1.0, m.math("POWER", m.math("MULTIPLY", cell, 1.55), 2.0))))

    height = m.math("MAXIMUM", nodules(640.0), m.math("MULTIPLY", nodules(1500.0), 0.5))
    col = m.mix(m.remap(height, 0.05, 0.7, 0, 1), tuple(c * 0.12 for c in color), color)
    stain = m.math("MULTIPLY", m.remap(m.noise(v, 60.0, 7.0), 0.4, 0.68, 0, 1), 0.55)
    col = m.mix(stain, col, (color[0] * 0.55, color[1] * 0.4, color[2] * 0.22))
    col = m.mix(_cavity(m), col, tuple(c * 0.25 for c in color))
    return m.finish(col=col, rough=m.remap(height, 0.3, 1.0, 0.55, 0.24), spec=0.55,
                    nor=m.bump(height, 0.8, 0.0006))


def lacquer(color, name="Lacquer"):
    """Japanese lacquer: dark depth, fine metal flecks and a hand-polished, slightly smudged coat."""
    m = Nodes(name, color, 0.0, 0.2)
    v = m.coords()
    deep = tuple(c * 0.3 for c in color)
    cloud = m.noise(v, 55.0, 8.0, 0.7)
    col = m.mix(m.remap(cloud, 0.38, 0.64, 0, 1), deep, color)
    brush = m.noise(m.coords((9, 700, 700)), 1.0, 5.0, 0.65)
    col = m.mix(m.remap(brush, 0.45, 0.7, 0, 0.45), col, tuple(min(1, c * 1.8) for c in color))

    def flecks(scale, amount):
        cell = m.node("TexVoronoi", {"Vector": v, "Scale": scale}).outputs["Color"]
        return m.math("GREATER_THAN", m.node("SeparateXYZ", {0: cell}).outputs[0], amount)

    gather = m.remap(m.noise(v, 30.0, 4.0), 0.42, 0.62, 0.15, 1)
    gold = m.math("MULTIPLY", m.math("MAXIMUM", flecks(1700.0, 0.935), flecks(3800.0, 0.95)), gather)
    col = m.mix(gold, col, (0.45, 0.28, 0.1))
    scratch = m.math("MAXIMUM", m.scratches(900.0, (0, 0.05, 0.02)), m.scratches(1800.0, (0.6, 0.9, 1.4)))
    smudge = m.remap(m.noise(v, 75.0, 9.0, 0.75), 0.5, 0.66, 0, 1)
    coat_rough = m.math("ADD", 0.025, m.math("MULTIPLY", smudge, 0.2))
    coat_rough = m.math("ADD", coat_rough, m.math("MULTIPLY", scratch, 0.25))
    ripple = m.bump(m.noise(v, 260.0, 2.0), 0.08, 0.0006, m.bump(m.noise(v, 24.0, 2.0), 0.12, 0.0025))
    return m.finish(col=col, metal=m.math("MULTIPLY", gold, 0.9), rough=m.remap(gold, 0, 1, 0.34, 0.22),
                    coat=1.0, cr=coat_rough, nor=ripple)


def bamboo():
    m = Nodes("Bamboo", (0.36, 0.2, 0.07), 0.0, 0.45)
    grain = m.noise(m.coords((60, 900, 900)), 1.0, 4.0)
    col = m.mix(m.remap(grain, 0.35, 0.65, 0, 1), (0.42, 0.25, 0.09), (0.2, 0.1, 0.03))
    return m.finish(col=col, rough=0.45)


def steel(hamon):
    """Blade steel. `u` is metres along the blade, `v` goes spine (1) to edge (0)."""
    m = Nodes("Blade steel", (0.55, 0.57, 0.6), 1.0, 0.18)
    v, u, c = m.attr("v"), m.attr("u"), m.coords()

    def wave(freq, amp, phase=0.0, sharp=False):
        s = m.math("SINE", m.math("ADD", m.math("MULTIPLY", u, freq), phase))
        if sharp:
            s = m.math("ABSOLUTE", s)
        return m.math("MULTIPLY", s, amp)

    jitter = m.math("SUBTRACT", m.noise(c, 85.0, 6.0, 0.7), 0.5)
    drift = m.math("SUBTRACT", m.noise(c, 23.0, 3.0), 0.5)      # keeps the pattern from repeating
    frill = m.math("SUBTRACT", m.noise(c, 420.0, 4.0, 0.7), 0.5)
    u = m.math("ADD", u, m.math("MULTIPLY", drift, 0.07))
    u = m.math("ADD", u, SHIFT[0])
    shapes = {
        "tide": m.math("ADD", m.math("ADD", wave(88, 0.19, 0.4, sharp=True), wave(455, 0.045, 0.0, True)),
                       m.math("MULTIPLY", jitter, 0.08)),
        "suguha": m.math("MULTIPLY", jitter, 0.03),
        "notare": m.math("ADD", m.math("ADD", wave(128, 0.04), wave(293, 0.03, 1.3)),
                         m.math("MULTIPLY", jitter, 0.2)),
        "gunome": m.math("ADD", wave(230, 0.13, sharp=True), m.math("MULTIPLY", jitter, 0.12)),
        "choji": m.math("ADD", m.math("ADD", wave(300, 0.17, sharp=True), wave(710, 0.06, 0.7, True)),
                        m.math("MULTIPLY", jitter, 0.22)),
    }
    shape = m.math("ADD", shapes[hamon], m.math("ADD", m.math("MULTIPLY", drift, 0.14),
                                                m.math("MULTIPLY", frill, 0.09)))
    base = {"tide": 0.15, "suguha": 0.26, "notare": 0.235, "gunome": 0.19, "choji": 0.15}[hamon]
    d = m.math("SUBTRACT", m.math("ADD", base, shape), v)
    cloud = m.math("SUBTRACT", m.noise(c, 1300.0, 6.0, 0.75), 0.5)
    d = m.math("ADD", d, m.math("MULTIPLY", cloud, 0.16))
    hard = m.remap(d, -0.07, 0.12, 0, 1)
    mist = m.math("SUBTRACT", m.remap(d, -0.11, -0.01, 0, 1), m.remap(d, -0.01, 0.07, 0, 1))
    speckle = m.remap(m.noise(c, 2600.0, 2.0), 0.55, 0.72, 0, 1)   # nie crystals along the line
    grain = m.noise(m.coords((11, 1, 190)), 6.0, 10.0, 0.72)
    hada = m.noise(m.coords((16, 300, 300)), 1.6, 9.0, 0.7)         # folded steel layers
    scratch = m.scratches(2400.0, (0, 1.35, 0))
    spine = m.remap(v, 0.655, 0.675, 0, 1)
    col = m.mix(m.remap(hada, 0.4, 0.6, 0, 1), (0.19, 0.205, 0.23), (0.48, 0.495, 0.52))
    col = m.mix(spine, col, (0.40, 0.415, 0.44))
    col = m.mix(m.math("MULTIPLY", hard, 0.8), col, (0.60, 0.61, 0.63))
    col = m.mix(m.math("MULTIPLY", mist, m.math("ADD", 0.45, m.math("MULTIPLY", speckle, 0.5))),
                col, (0.86, 0.87, 0.89))
    rough = m.math("ADD", m.remap(hada, 0.35, 0.65, 0.11, 0.21), m.math("MULTIPLY", hard, 0.17))
    rough = m.math("ADD", rough, m.math("MULTIPLY", mist, 0.2))
    rough = m.math("SUBTRACT", rough, m.math("MULTIPLY", spine, 0.07))
    rough = m.math("ADD", rough, m.math("MULTIPLY", scratch, 0.1))
    height = m.math("ADD", grain, m.math("MULTIPLY", hada, 0.5))
    height = m.math("ADD", height, m.math("MULTIPLY", scratch, -0.35))
    return m.finish(col=col, metal=1.0, rough=rough, nor=m.bump(height, 0.14, 0.0003))


def library(spec):
    """All materials for one build, keyed by the names parts ask for."""
    rng = random.Random(int(spec["seed"]))
    SHIFT[:] = [rng.uniform(-3, 3) for _ in range(3)]
    return {
        "steel": steel(spec["hamon"]),
        "fitting": fitting(linear(spec["fitting_color"])),
        "iron": iron(linear(spec["iron_color"])),
        "ito": braid(linear(spec["ito_color"]), "Ito silk"),
        "sageo": braid(linear(spec["sageo_color"]), "Sageo silk"),
        "same": rayskin(linear(spec["same_color"])),
        "lacquer": lacquer(linear(spec["saya_color"]), "Saya lacquer"),
        "accent": lacquer(linear(spec["accent_color"]), "Accent lacquer"),
        "bamboo": bamboo(),
    }
