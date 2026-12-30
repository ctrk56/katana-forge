"""Render the vertical assembly video frames. Re-running skips finished frames.

    blender -b --python-exit-code 1 -P tools/promo/render.py                 # all frames, then mux
    blender -b --python-exit-code 1 -P tools/promo/render.py -- 40 300 900   # test frames only
"""
import json
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from katanaforge import build, config, scene  # noqa: E402
from katanaforge.materials import Nodes  # noqa: E402

FPS = 24
SIZE = (int(os.environ.get("W", "864")), int(os.environ.get("W", "864")) * 16 // 9)   # upscaled to 1080x1920
SAMPLES = int(os.environ.get("SPP", "16"))
LENS = 85.0
OUT = os.path.join(ROOT, "video")
UP = Matrix.Rotation(-math.pi / 2, 3, "Y")      # sword stands vertical, tip up
TILT = {"seppa_front", "seppa_back", "tsuba"}    # shown face on until seated
# where each part waits before assembly: (x, z) in the vertical frame
STAGE = {
    "blade": (0.075, 0.22), "habaki": (-0.085, 0.36), "seppa_front": (-0.085, 0.30), "tsuba": (-0.085, 0.22),
    "seppa_back": (-0.085, 0.14), "fuchi": (-0.085, 0.085), "tsuka": (-0.085, -0.08), "kashira": (-0.085, -0.24),
    "ito": (-0.14, -0.08), "menuki": (-0.03, -0.08), "mekugi": (-0.03, -0.22),
    "saya": (0.16, 0.20), "kurikata": (0.16, -0.22), "sageo": (0.075, -0.32),
}
# part -> (shot it moves in, start and end as a fraction of that shot)
MOVES = {
    "blade": ("blade", 0.0, 0.5), "habaki": ("habaki", 0.1, 0.75),
    "seppa_front": ("tsuba", 0.0, 0.3), "tsuba": ("tsuba", 0.25, 0.75), "seppa_back": ("tsuba", 0.6, 0.9),
    "fuchi": ("tsuka", 0.0, 0.34), "tsuka": ("tsuka", 0.24, 0.7), "kashira": ("tsuka", 0.62, 0.92),
    "menuki": ("ito", 0.0, 0.35), "ito": ("ito", 0.35, 0.85), "mekugi": ("mekugi", 0.1, 0.7),
    "saya": ("saya", 0.0, 0.45), "kurikata": ("saya", 0.3, 0.6), "sageo": ("saya", 0.5, 0.85),
}
SHEATH_X = 0.12
# these go on from the tang end and slide up into place, as on a real sword
THREADED = {"habaki", "seppa_front", "tsuba", "seppa_back", "fuchi", "tsuka", "kashira"}
# camera per shot: (x, z, visible height) at the start and at the end of the shot
CAMERA = {
    "intro":  ((0.0, 0.08, 1.45), (0.0, 0.10, 1.22)),
    "blade":  ((0.0, -0.02, 0.50), (-0.02, 0.55, 0.50)),
    "habaki": ((-0.03, 0.06, 0.70), (-0.01, -0.06, 0.46)),
    "tsuba":  ((-0.03, 0.03, 0.62), (0.0, -0.07, 0.46)),
    "tsuka":  ((-0.04, -0.12, 0.74), (0.0, -0.15, 0.54)),
    "ito":    ((-0.02, -0.14, 0.50), (0.0, -0.15, 0.40)),
    "mekugi": ((0.0, -0.10, 0.34), (0.0, -0.06, 0.22)),
    "saya":   ((0.07, 0.17, 1.30), (0.06, 0.20, 1.22)),
    "mix":    ((0.0, 0.20, 1.30), (0.0, 0.20, 1.20)),
    "outro":  ((0.0, 0.20, 1.20), (0.0, 0.18, 1.12)),
}


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, f):
    return a + (b - a) * f


def part_key(slot, obj):
    return obj.name.split(".")[0] if slot == "seppa" else slot


def threaded(start, home, f, entry_z, bow_k):
    """Swing round below the tang end, then slide up along the blade's curve."""
    def along(z):                                     # x of the curved axis at height z
        return home.x + bow_k * (z * z - home.z * home.z)

    if f < 0.45:
        g = ease(f / 0.45)
        entry = Vector((along(entry_z), home.y, entry_z))
        corner = Vector((start.x, home.y, entry_z))
        point = start.lerp(corner, g).lerp(corner.lerp(entry, g), g)
        point.y -= 0.06 * math.sin(math.pi * g)       # pass in front of the waiting parts
        return point
    z = lerp(entry_z, home.z, ease((f - 0.45) / 0.55))
    return Vector((along(z), home.y, z))


def collect(built):
    parts = {}
    for slot, col in built.items():
        for obj in col.objects:
            parts.setdefault(part_key(slot, obj), []).append(obj)
    centres = {}
    for key, objs in parts.items():
        lo, hi = scene._corners(objs)
        centres[key] = (lo + hi) / 2
    return parts, centres


def put(objs, centre, target, spin, face=0.0):
    """Stand the part up with its centre at `target`; `spin` turns it, `face` tips its top view to the camera."""
    rot = Matrix.Rotation(face, 3, "X") @ Matrix.Rotation(spin, 3, "Z") @ UP
    for obj in objs:
        obj.rotation_euler = rot.to_euler()
        obj.location = target - rot @ centre


def show(objs, visible):
    for obj in objs:
        obj.hide_render = not visible


class Caption:
    """Text fixed to the camera, inside TikTok's safe area."""

    def __init__(self, camera, name, height, size, color, fit=17):
        self.fit = fit
        curve = bpy.data.curves.new(name, "FONT")
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        m = Nodes(name, color, 0.0, 1.0)
        glow = m.node("Emission", {0: (*color, 1), 1: 1.6}).outputs[0]
        m.tree.links.new(glow, m.out.inputs[0])
        curve.materials.append(m.mat)
        self.obj = bpy.data.objects.new(name, curve)
        bpy.context.scene.collection.objects.link(self.obj)
        self.obj.parent = camera
        self.obj.visible_shadow = False
        d = 0.25                                            # just in front of the lens
        frame_h = d * 36 / LENS
        self.obj.location = (0, height * frame_h, -d)
        self.base = size * frame_h
        self.curve = curve
        dark = Nodes(name + "_shadow", (0.0, 0.0, 0.0), 0.0, 1.0)
        black = dark.node("Emission", {0: (0.004, 0.003, 0.002, 1), 1: 1.0}).outputs[0]
        dark.tree.links.new(black, dark.out.inputs[0])
        back = curve.copy()
        back.materials[0] = dark.mat
        back.offset = 0.00006                               # a fattened outline behind the text
        self.shadow = bpy.data.objects.new(name + "_shadow", back)
        bpy.context.scene.collection.objects.link(self.shadow)
        self.shadow.parent = camera
        self.shadow.visible_shadow = False
        self.shadow.location = (0.00004, height * frame_h - 0.00012, -d - 0.00005)

    def set(self, text, scale=1.0):
        self.curve.body = text
        widest = max(1, len(text))
        self.curve.size = min(self.base, self.base * self.fit / widest) * scale
        self.obj.hide_render = not text
        self.shadow.data.body, self.shadow.data.size = text, self.curve.size
        self.shadow.hide_render = not text


def main():
    with open(os.path.join(OUT, "timeline.json"), encoding="utf-8") as fh:
        shots = json.load(fh)
    by_id = {s["id"]: s for s in shots}
    spec = config.resolve("monsoon")
    built = build.build(spec)
    parts, centres = collect(built)
    others = []
    for preset in ("classic", "sakura", "kuro"):            # for the mix-and-match shot
        extra = build.build(config.resolve(preset, overrides={"sageo": "coil"}), reset=False)
        for i, col in enumerate(extra.values()):
            col.name = f"{preset}_{i}"
        for slot in scene.SCABBARD:                          # only the swords themselves appear
            if slot in extra:
                show(list(extra[slot].objects), False)
        others.append(collect({s: c for s, c in extra.items() if s not in scene.SCABBARD}))

    tang_end = scene._corners(parts["blade"])[0].x
    half = {key: (scene._corners(objs)[1].x - scene._corners(objs)[0].x) / 2 for key, objs in parts.items()}
    entry = {key: tang_end - half[key] - 0.014 for key in THREADED}
    entry["kashira"] = -0.0155 - spec["handle"] / 1000 - 0.05     # caps the far end of the handle
    bow_k = 4 * spec["sori"] / 1000 / (spec["length"] / 1000) ** 2

    scene.studio()
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.lens, cam.data.sensor_fit, cam.data.sensor_height = LENS, "VERTICAL", 36
    cam.rotation_euler = (math.pi / 2, 0, 0)
    sc.render.resolution_x, sc.render.resolution_y = SIZE
    sc.cycles.samples = SAMPLES
    sc.cycles.adaptive_threshold = 0.03
    sc.render.use_persistent_data = True
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 95
    title = Caption(cam, "title", 0.385, 0.052, (0.95, 0.9, 0.8))
    sub = Caption(cam, "sub", 0.332, 0.032, (0.92, 0.74, 0.55), fit=28)
    rim = bpy.data.objects["Rim"]
    lights = [o for o in sc.collection.objects if o.type == "LIGHT"]
    power = {o: o.data.energy for o in lights}
    base_exposure = sc.view_settings.exposure

    total = shots[-1]["start"] + shots[-1]["length"]
    frames = int(total * FPS)
    folder = os.path.join(OUT, "frames")
    os.makedirs(folder, exist_ok=True)
    wanted = [int(a) for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else None

    for frame in wanted or range(frames):
        path = os.path.join(folder, f"f{frame:05d}.jpg")
        if os.path.exists(path) and not wanted:
            continue
        now = frame / FPS
        shot = next(s for s in reversed(shots) if now >= s["start"])
        local = (now - shot["start"]) / shot["length"]
        sid = shot["id"]
        late = sid in ("mix", "outro", "reveal")

        for key, objs in parts.items():
            move_in, a, b = MOVES[key]
            m = by_id[move_in]
            r = min(1.0, max(0.0, (now - (m["start"] + a * m["length"])) / ((b - a) * m["length"])))
            f = ease(r)
            home = UP @ centres[key]
            if key in scene.SCABBARD:
                home = home + Vector((SHEATH_X, 0, 0))
            sx, sz = STAGE[key]
            drift = 0.004 * math.sin(now * 1.3 + len(key))
            start = Vector((sx, -0.03, sz + drift))
            if key in THREADED:
                target = threaded(start, home, r, entry[key], bow_k)
            elif key == "mekugi":                       # line up in front of its hole, then push in
                front = home + Vector((0, -0.05, 0))
                target = start.lerp(front, ease(r / 0.6)) if r < 0.6 else front.lerp(home, ease((r - 0.6) / 0.4))
            else:
                target = start.lerp(home, f) + Vector((0, -0.10 * math.sin(math.pi * f), 0))
            turn = math.pi / 2 if key in TILT else 0.0
            face, spin = turn * (1 - ease((r - 0.15) / 0.25)), 0.0
            if sid == "intro":
                spin += 0.25 * math.sin(now * 0.9 + sz * 9)
            if sid in ("mix", "outro"):                        # make room for the other styles
                g = ease(local * 4) if sid == "mix" else 1.0
                target = target + Vector(((-0.115 if key not in scene.SCABBARD else 0.0) * g, 0, 0))
            put(objs, centres[key], target, spin, face)
            visible = not (key in scene.SCABBARD and (sid in ("mix", "outro") or sid not in ("intro", "saya", "reveal")))
            show(objs, visible)

        for n, (group, mids) in enumerate(others):
            visible = sid in ("mix", "outro")
            delay = ease((local * by_id["mix"]["length"] - 0.5 - n * 0.55) / 0.9) if sid == "mix" else 1.0
            column = (-0.035, 0.045, 0.125)[n]
            for key, objs in group.items():
                home = UP @ mids[key]
                put(objs, mids[key], home + Vector((column + (1 - delay) * 0.5, 0, 0)), 0.0)
                show(objs, visible)

        # camera
        exposure, strength = base_exposure, 1.0
        cam.data.dof.use_dof = False
        if sid == "reveal":
            secs = local * shot["length"]
            if secs < 0.25:                                    # black before the hit
                exposure, x, z, h = -12, 0.0, -0.02, 0.24
            elif secs < 3.5:                                   # glide up from the guard
                f = ease((secs - 0.25) / 3.25)
                exposure = lerp(-5.0, base_exposure - 1.1, ease((secs - 0.25) / 1.6))
                x, z, h = lerp(0.0, -0.015, f), lerp(-0.01, 0.30, f), lerp(0.20, 0.30, f)
            elif secs < 5.6:                                   # run along the tip
                f = ease((secs - 3.5) / 2.1)
                x, z, h = lerp(-0.02, -0.045, f), lerp(0.42, 0.66, f), 0.30
            else:                                              # pull back to the whole sword
                f = ease((secs - 5.6) / 2.2)
                x, z, h = lerp(-0.045, 0.055, f), lerp(0.66, 0.24, f), lerp(0.34, 1.38, f)
            rim.location.z = lerp(-0.6, 1.0, (secs % 3.0) / 3.0)
            strength = 1.0 + 1.4 * math.exp(-((secs - 0.6) / 0.5) ** 2)
            title.set("MONSOON" if secs > 6.0 else "", ease((secs - 6.0) / 0.5) * 0.2 + 0.8)
            sub.set("KATANA FORGE  ·  FREE ON GITHUB" if secs > 6.6 else "")
            if secs >= 3.5:
                exposure = base_exposure - 1.1
        else:
            (x0, z0, h0), (x1, z1, h1) = CAMERA[sid]
            f = ease(local)
            x, z, h = lerp(x0, x1, f), lerp(z0, z1, f), lerp(h0, h1, f)
            # blend in from where the previous shot ended, so there are no jumps
            i = next(k for k, s in enumerate(shots) if s["id"] == sid)
            if i:
                px, pz, ph = CAMERA[shots[i - 1]["id"]][1]
                g = ease(local * shot["length"] / 0.9)
                x, z, h = lerp(px, x, g), lerp(pz, z, g), lerp(ph, h, g)
            rim.location.z = 0.75
            title.set(shot["title"])
            sub.set(shot["sub"])
        cam.location = (x, scene.SURFACE - h * LENS / 36, z)
        sc.view_settings.exposure = exposure
        for o in lights:
            o.data.energy = power[o] * (strength if o is rim else 1.0)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)

    if wanted:
        return
    for lang in ("en", "ja"):
        final = os.path.join(OUT, f"katana_forge_tiktok_{lang}.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", os.path.join(folder, "f%05d.jpg"),
                        "-i", os.path.join(OUT, "audio", f"mix_{lang}.wav"), "-vf", "scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-preset", "slow",
                        "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                        "-movflags", "+faststart", final], check=True)
        print("video ->", final)

main()
