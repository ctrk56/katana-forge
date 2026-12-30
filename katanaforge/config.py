"""Options, their limits, and how presets, JSON files and flags are merged."""
import json
import os
import re

from .registry import PARTS, SLOTS

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRESET_DIR = os.path.join(ROOT, "presets")

# name: (default, minimum, maximum, help). Lengths are millimetres.
NUMBERS = {
    "length": (720, 200, 1100, "blade length, habaki to tip (nagasa)"),
    "handle": (265, 90, 420, "handle length (tsuka)"),
    "width": (31, 22, 42, "blade width at the base"),
    "sori": (17, 0, 45, "depth of the blade curve"),
    "guard": (38, 26, 55, "guard radius"),
    "seed": (1, 1, 999999, "which individual: grain, scratches, temper line, wrap"),
}
CHOICES = {
    "kissaki": ("chu", ("ko", "chu", "o"), "tip length: small, medium, large"),
    "hamon": ("tide", ("tide", "suguha", "notare", "gunome", "choji"), "temper line pattern"),
}
FLAGS = {"bohi": (False, "cut a fuller (groove) along the blade")}
COLORS = {
    "ito_color": ("#18223f", "handle wrap"),
    "saya_color": ("#0a2a2e", "scabbard lacquer"),
    "accent_color": ("#5e2413", "scabbard band"),
    "sageo_color": ("#1d5456", "scabbard cord"),
    "fitting_color": ("#b08b72", "habaki, seppa and trim metal"),
    "iron_color": ("#302f32", "guard, fuchi and kashira metal"),
    "same_color": ("#e6dfcf", "ray skin under the wrap"),
}
VARIANT_DEFAULTS = {
    "blade": "shinogi", "habaki": "plain", "seppa": "pair", "tsuba": "monsoon",
    "fuchi": "banded", "tsuka": "samegawa", "ito": "hineri", "menuki": "drop",
    "mekugi": "bamboo", "kashira": "dome", "saya": "rain", "kurikata": "horn",
    "sageo": "bow",
}


def defaults():
    spec = {k: v[0] for table in (NUMBERS, CHOICES, FLAGS, COLORS) for k, v in table.items()}
    spec.update(VARIANT_DEFAULTS)
    return spec


def presets():
    return sorted(f[:-5] for f in os.listdir(PRESET_DIR) if f.endswith(".json"))


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    data.pop("_about", None)
    return data


def resolve(preset=None, config=None, overrides=None):
    """defaults < preset < config file < command line."""
    spec = defaults()
    if preset:
        if preset not in presets():
            raise ValueError(f"unknown preset '{preset}', choose from: {', '.join(presets())}")
        spec.update(read_json(os.path.join(PRESET_DIR, preset + ".json")))
    if config:
        spec.update(read_json(config))
    spec.update(overrides or {})
    validate(spec)
    return spec


def validate(spec):
    unknown = set(spec) - set(defaults())
    if unknown:
        raise ValueError(f"unknown option(s): {', '.join(sorted(unknown))}")
    for key, (_, low, high, _h) in NUMBERS.items():
        value = spec[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
            raise ValueError(f"{key} must be a number from {low} to {high}, got {value!r}")
    for key, (_, allowed, _h) in CHOICES.items():
        if spec[key] not in allowed:
            raise ValueError(f"{key} must be one of {', '.join(allowed)}, got {spec[key]!r}")
    for key in FLAGS:
        if not isinstance(spec[key], bool):
            raise ValueError(f"{key} must be true or false")
    for key in COLORS:
        if not isinstance(spec[key], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", spec[key]):
            raise ValueError(f"{key} must look like #aa3344, got {spec[key]!r}")
    for slot in SLOTS:
        allowed = list(PARTS[slot]) + ["none"]
        if spec[slot] not in allowed:
            raise ValueError(f"{slot} must be one of {', '.join(allowed)}, got {spec[slot]!r}")
