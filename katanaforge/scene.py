"""Lay the parts out, light them and render."""
import math

import bpy
from mathutils import Matrix, Vector

from .materials import Nodes

SURFACE = 0.055                          # depth of the table the parts lie on
# exploded view, top row first. "seppa_back" means one object of the seppa part.
ROWS = (("blade",), ("kashira", "tsuka", "fuchi", "seppa_back", "tsuba", "seppa_front", "habaki"),
        ("ito", "menuki", "mekugi"), ("saya",), ("kurikata", "sageo"))
LABELS = {
    "blade": "BLADE  \u00b7  nagasa + nakago", "kashira": "KASHIRA\npommel", "tsuka": "TSUKA + SAME\ncore, ray skin",
    "fuchi": "FUCHI\ncollar", "seppa_back": "SEPPA\nspacer", "tsuba": "TSUBA\nguard", "seppa_front": "SEPPA\nspacer",
    "habaki": "HABAKI\nblade collar", "ito": "TSUKA-ITO\nwrap", "menuki": "MENUKI\nornaments", "mekugi": "MEKUGI\npeg",
    "saya": "SAYA  \u00b7  scabbard", "kurikata": "KURIKATA\nknob", "sageo": "SAGEO\ncord",
}
FACE_ON = ("seppa", "tsuba", "mekugi")   # turned to show their outline when exploded
SCABBARD = ("saya", "kurikata", "sageo")
VIEWS = ("full", "exploded", "hero")


def _corners(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return (Vector(min(p[i] for p in pts) for i in range(3)),
            Vector(max(p[i] for p in pts) for i in range(3)))


def _rest(objs):
    """Lay a group on the table so it casts contact shadows."""
    drop = SURFACE - _corners(objs)[1].y
    for o in objs:
        o.location.y += drop


def label(text, x, z, size, key="x"):
    curve = bpy.data.curves.new("label", "FONT")
    curve.body, curve.size = text, size
    curve.align_x, curve.align_y, curve.space_line = "CENTER", "TOP", 1.15
    mat = bpy.data.materials.get("Label")
    if not mat:
        m = Nodes("Label", (0.6, 0.55, 0.45), 0.0, 1.0)
        glow = m.node("Emission", {0: (0.85, 0.78, 0.64, 1), 1: 1.25}).outputs[0]
        m.tree.links.new(glow, m.out.inputs[0])
        mat = m.mat
    curve.materials.append(mat)
    obj = bpy.data.objects.new("label_" + key, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location, obj.rotation_euler = (x, SURFACE - 0.001, z), (math.pi / 2, 0, 0)


def _explode(built):
    groups = {}
    for slot, col in built.items():
        for obj in col.objects:
            key = obj.name.split(".")[0] if slot == "seppa" else slot
            groups.setdefault(key, []).append(obj)
    for key, objs in groups.items():
        if key.split("_")[0] in FACE_ON:
            for obj in objs:             # spin 90 degrees about the part's own centre
                pivot = sum((Vector(c) for c in obj.bound_box), Vector()) / 8
                turn = Matrix.Rotation(math.pi / 2, 3, "Z")
                obj.rotation_euler = (0, 0, math.pi / 2)
                obj.location = pivot - turn @ pivot
    length = _corners(groups.get("blade") or [o for g in groups.values() for o in g])
    size = max(0.012, (length[1].x - length[0].x) * 0.0135)
    top = 0.0
    for row in ROWS:
        keys = [k for k in row if k in groups]
        if not keys:
            continue
        boxes = {k: _corners(groups[k]) for k in keys}
        widths = {k: max(b[1].x - b[0].x, size * 6) for k, b in boxes.items()}
        height = max(b[1].z - b[0].z for b in boxes.values())
        gap = size * 1.6
        x = -(sum(widths.values()) + gap * (len(keys) - 1)) / 2
        for k in keys:
            lo, hi = boxes[k]
            shift = Vector((x + widths[k] / 2 - (lo.x + hi.x) / 2, 0, top - height / 2 - (lo.z + hi.z) / 2))
            for o in groups[k]:
                o.location += shift
            _rest(groups[k])
            label(LABELS[k], x + widths[k] / 2, top - height - size * 0.9, size, k)
            x += widths[k] + gap
        top -= height + size * 5.2


def arrange(built, spec, view):
    """Move whole parts for a view. Rebuilds nothing."""
    for obj in [o for o in bpy.context.scene.collection.objects if o.name.startswith("label_")]:
        bpy.data.objects.remove(obj)
    for slot, col in built.items():
        for obj in col.objects:
            obj.location, obj.rotation_euler = (0, 0, 0), (0, 0, 0)
            if view and view != "exploded" and slot in SCABBARD:
                obj.location.z = -0.14
    if view == "exploded":
        _explode(built)
    elif view == "full":
        for slots in (tuple(s for s in built if s not in SCABBARD), SCABBARD):
            objs = [o for s in slots if s in built for o in built[s].objects]
            if objs:
                _rest(objs)


def _wood():
    """Walnut planks: every board has its own tone, grain spacing and knots."""
    m = Nodes("Walnut table", (0.06, 0.032, 0.018), 0.0, 0.5)
    v = m.coords()
    xyz = m.node("SeparateXYZ", {0: v})
    x, z = xyz.outputs[0], xyz.outputs[2]
    across = m.math("ADD", m.math("MULTIPLY", z, 7.3), 0.31)          # boards about 14 cm wide
    board = m.math("FLOOR", across)

    def per_board(seed):
        n = m.node("TexWhiteNoise", noise_dimensions="1D")
        m.set(n, "W", m.math("ADD", board, seed))
        return n.outputs["Value"]

    shift = m.math("MULTIPLY", per_board(1.7), 9.0)
    local = m.node("CombineXYZ", {0: m.math("ADD", x, shift), 1: 0.0, 2: m.math("ADD", z, shift)}).outputs[0]

    def stretched(sx, sz, detail=5.0, rough=0.6):
        vec = m.node("Mapping", {"Vector": local, "Scale": (sx, 1, sz)}).outputs[0]
        return m.noise(vec, 1.0, detail, rough)

    knot_vec = m.node("Mapping", {"Vector": local, "Scale": (2.6, 1, 9.0)}).outputs[0]
    knot_d = m.node("TexVoronoi", {"Vector": knot_vec, "Scale": 1.0}, feature="F1").outputs[0]
    knot = m.remap(knot_d, 0.05, 0.22, 1, 0)
    swirl = m.math("ADD", m.math("MULTIPLY", stretched(1.3, 6, 3.0), 0.09),       # wandering grain
                   m.math("MULTIPLY", m.remap(knot_d, 0.0, 0.5, 1, 0), 0.028))
    lines = m.math("MULTIPLY", m.math("ADD", z, swirl), m.math("ADD", 520.0, m.math("MULTIPLY", per_board(3.1), 420.0)))
    ring_wave = m.math("ADD", m.math("MULTIPLY", m.math("SINE", lines), 0.5), 0.5)
    late = m.math("MULTIPLY", m.math("POWER", ring_wave, 3.0), m.remap(stretched(3, 45), 0.35, 0.7, 0.25, 1))
    figure = m.remap(stretched(1.8, 22, 8.0, 0.65), 0.3, 0.7, 0, 1)
    pores = m.remap(stretched(90, 900, 2.0), 0.58, 0.68, 0, 1)
    col = m.mix(figure, (0.036, 0.018, 0.009), (0.105, 0.056, 0.028))
    col = m.mix(m.math("MULTIPLY", per_board(5.9), 0.75), col, (0.15, 0.085, 0.042))
    col = m.mix(m.math("MULTIPLY", per_board(8.3), 0.6), col, (0.02, 0.011, 0.007))
    col = m.mix(m.math("MULTIPLY", late, 0.72), col, (0.011, 0.006, 0.003))
    col = m.mix(m.math("MULTIPLY", pores, 0.4), col, (0.008, 0.005, 0.003))
    broad = m.remap(stretched(2.2, 3.5, 4.0), 0.4, 0.66, 0, 0.55)
    col = m.mix(broad, col, (0.014, 0.008, 0.005))
    col = m.mix(knot, col, (0.012, 0.006, 0.003))
    seam = m.remap(m.math("ABSOLUTE", m.math("SUBTRACT", m.math("FRACT", across), 0.5)), 0.487, 0.497, 0, 1)
    col = m.mix(seam, col, (0.002, 0.0014, 0.001))
    height = m.math("ADD", m.math("MULTIPLY", late, 0.35), m.math("MULTIPLY", pores, -0.18))
    height = m.math("ADD", height, m.math("MULTIPLY", seam, -2.5))
    rough = m.math("ADD", m.remap(figure, 0, 1, 0.5, 0.36), m.math("MULTIPLY", late, 0.08))
    return m.finish(col=col, rough=rough, spec=0.4, nor=m.bump(height, 0.6, 0.0009))


def use_gpu(scene):
    """Render on Metal, OptiX, CUDA, HIP or oneAPI if present, else the CPU."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == kind for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == kind
            scene.cycles.device = "GPU"
            return


def studio():
    """Walnut table, a large softbox, a rim strip, a low fill and a camera."""
    scene = bpy.context.scene
    wood = _wood()
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata([(-6, SURFACE, -5), (6, SURFACE, -5), (6, SURFACE, 5), (-6, SURFACE, 5)], [], [(0, 1, 2, 3)])
    me.materials.append(wood)
    scene.collection.objects.link(bpy.data.objects.new("Backdrop", me))

    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.32, 0.36, 0.45, 1), 0.3
    for name, pos, w, h, power, color in (
            ("Softbox", (-0.55, -0.75, 0.85), 0.9, 0.9, 20, (1, 0.93, 0.84)),
            ("Rim", (0.25, -0.22, 0.75), 1.8, 0.09, 9, (0.78, 0.87, 1)),
            ("Fill", (1.1, -1.1, -0.55), 0.5, 1.2, 5, (0.66, 0.78, 1)),
            ("Kicker", (-1.2, -0.2, -0.15), 0.12, 0.9, 4, (1, 0.8, 0.6))):
        light = bpy.data.lights.new(name, "AREA")
        light.shape, light.size, light.size_y = "RECTANGLE", w, h
        light.energy, light.color = power, color
        obj = bpy.data.objects.new(name, light)
        scene.collection.objects.link(obj)
        obj.location = pos
        obj.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()

    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.clip_start = 0.01
    scene.render.engine = "CYCLES"
    use_gpu(scene)
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.3


def frame(built, spec, view, width):
    """Point the camera so the view fits."""
    scene = bpy.context.scene
    cam = scene.camera
    objs = [o for col in built.values() for o in col.objects]
    objs += [o for o in scene.collection.objects if o.name.startswith("label_")]
    lo, hi = _corners(objs)
    mid, size = (lo + hi) / 2, hi - lo
    if view == "hero":
        target = Vector((0.025, 0, 0.0))
        pos = target + Vector((0.19, -0.34, 0.13))
        cam.data.lens, height = 70, int(width * 0.625)
        cam.data.dof.use_dof, cam.data.dof.aperture_fstop = True, 4.0
        cam.data.dof.focus_distance = (target - pos).length
    else:
        cam.data.lens = 100
        pad = size.x * 0.045
        height = int(width * max(0.4, min(0.8, (size.z + pad) / (size.x + pad))))
        span = max(size.x + pad, (size.z + pad) * width / height)
        target = Vector((mid.x, SURFACE, mid.z))
        pos = target + Vector((0, -span * cam.data.lens / cam.data.sensor_width, 0))
        cam.data.dof.use_dof = False
    f = (target - pos).normalized()
    right = f.cross(Vector((0, 0, 1))).normalized()
    cam.location = pos
    cam.rotation_euler = Matrix((right, right.cross(f), -f)).transposed().to_euler()
    scene.render.resolution_x, scene.render.resolution_y = width, height


def render(built, spec, view, path, samples, width):
    scene = bpy.context.scene
    arrange(built, spec, view)
    frame(built, spec, view, width)
    scene.cycles.samples = samples
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
