"""katana-forge command line.

    blender -b --python-exit-code 1 -P forge.py -- [flags]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from katanaforge import __version__, config  # noqa: E402
from katanaforge.registry import PARTS, SLOTS, load_plugin  # noqa: E402

EXPORTS = ("blend", "glb", "stl")


def parser():
    p = argparse.ArgumentParser(prog="forge.py", allow_abbrev=False, add_help=False,
                                description="Forge a customizable katana in Blender.")
    g = p.add_argument_group("INPUT")
    g.add_argument("-preset", help="start from a preset: " + ", ".join(config.presets()))
    g.add_argument("-config", help="JSON file of options (overrides the preset)")
    g.add_argument("-plugin", action="append", default=[], help="Python file that adds your own parts")
    g = p.add_argument_group("PARTS (a variant name, or none)")
    for slot in SLOTS:
        g.add_argument(f"-{slot}", metavar="NAME", help=f"default: {config.VARIANT_DEFAULTS[slot]}")
    g = p.add_argument_group("SHAPE")
    for key, (default, low, high, text) in config.NUMBERS.items():
        g.add_argument(f"-{key}", type=int if key == "seed" else float, metavar="N",
                       help=f"{text}, {low}-{high} (default {default})")
    for key, (default, allowed, text) in config.CHOICES.items():
        g.add_argument(f"-{key}", metavar="NAME", help=f"{text}: {', '.join(allowed)} (default {default})")
    for key, (_, text) in config.FLAGS.items():
        g.add_argument(f"-{key}", action=argparse.BooleanOptionalAction, help=text)
    g = p.add_argument_group("COLOURS (#rrggbb)")
    for key, (default, text) in config.COLORS.items():
        g.add_argument("-" + key.replace("_", "-"), dest=key, metavar="HEX", help=f"{text} (default {default})")
    g = p.add_argument_group("OUTPUT")
    g.add_argument("-o", "-output", dest="output", default="output", help="folder to write (default: output)")
    g.add_argument("-export", default="blend", help="comma list of blend, glb, stl, or none")
    g.add_argument("-render", default="", help="comma list of full, exploded, hero")
    g.add_argument("-samples", type=int, default=96, help="render quality (default 96)")
    g.add_argument("-size", type=int, default=1600, help="render width in pixels (default 1600)")
    g = p.add_argument_group("INFO")
    g.add_argument("-list", action="store_true", help="list every part and preset")
    g.add_argument("-silent", action="store_true", help="no banner")
    g.add_argument("-version", action="store_true")
    g.add_argument("-h", "-help", action="help", help="show this help")
    return p


def main(argv):
    args = parser().parse_args(argv)
    if args.version:
        print(f"katana-forge {__version__}")
        return
    if not args.silent:
        print(f"\n  katana-forge v{__version__}  |  one sword, thirteen swappable parts\n")

    from katanaforge import build, export, scene  # needs bpy
    for path in args.plugin:
        load_plugin(path)

    if args.list:
        for slot in SLOTS:
            print(f"{slot}:")
            for name, fn in PARTS[slot].items():
                print(f"  {name:10} {fn.help}")
        print("presets:", ", ".join(config.presets()))
        return

    exports = [] if args.export == "none" else [e for e in args.export.split(",") if e]
    views = [v for v in args.render.split(",") if v]
    if set(exports) - set(EXPORTS):
        raise ValueError(f"-export takes {', '.join(EXPORTS)} or none")
    if set(views) - set(scene.VIEWS):
        raise ValueError(f"-render takes {', '.join(scene.VIEWS)}")

    overrides = {k: v for k, v in vars(args).items() if k in config.defaults() and v is not None}
    spec = config.resolve(args.preset, args.config, overrides)
    built = build.build(spec)
    out = os.path.abspath(args.output)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "katana.json"), "w", encoding="utf-8") as fh:
        json.dump(spec, fh, indent=2)

    if views or "blend" in exports:
        scene.studio()
        scene.arrange(built, spec, "full")
        scene.frame(built, spec, "full", args.size)
    if "blend" in exports:
        export.save_blend(built, os.path.join(out, "katana.blend"))
    for view in views:
        scene.render(built, spec, view, os.path.join(out, f"{view}.png"), args.samples, args.size)
    scene.arrange(built, spec, "")               # export parts in assembled position
    if "stl" in exports:
        report = export.export_stl(built, os.path.join(out, "stl"))
        leaky = {slot: n for slot, n in report.items() if n}
        print("STL watertight check:", "all parts closed" if not leaky else f"open edges {leaky}")
    if "glb" in exports:
        export.export_glb(built, os.path.join(out, "katana.glb"))
    print(f"forged {len(built)} parts -> {out}")


if __name__ == "__main__":
    try:
        main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    except (ValueError, OSError) as err:
        print(f"error: {err}", file=sys.stderr)
        sys.exit(2)
