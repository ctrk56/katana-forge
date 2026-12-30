"""Every part is a function registered under a slot and a variant name."""
import importlib.util
import os

# Build order. Each slot becomes one Blender collection and one exported file.
SLOTS = ("blade", "habaki", "seppa", "tsuba", "fuchi", "tsuka", "ito", "menuki",
         "mekugi", "kashira", "saya", "kurikata", "sageo")

PARTS = {slot: {} for slot in SLOTS}


def part(slot, name, help=""):
    """Decorator: `@part("tsuba", "star", "five point star")`."""
    if slot not in PARTS:
        raise ValueError(f"unknown slot '{slot}', choose from: {', '.join(SLOTS)}")

    def register(fn):
        fn.help = help
        PARTS[slot][name] = fn
        return fn

    return register


def load_plugin(path):
    """Import a user's .py file so its @part functions get registered."""
    if not os.path.isfile(path):
        raise ValueError(f"plugin not found: {path}")
    name = "kf_plugin_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
