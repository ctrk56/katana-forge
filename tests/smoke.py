"""Build every part variant and preset once.

    blender -b --python-exit-code 1 -P tests/smoke.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from katanaforge import build, config  # noqa: E402
from katanaforge.registry import PARTS, SLOTS, load_plugin  # noqa: E402

load_plugin(os.path.join(ROOT, "examples", "star_tsuba.py"))

cases = [("preset " + p, {"preset": p}) for p in config.presets()]
cases += [(f"{s}={v}", {"overrides": {s: v}}) for s in SLOTS for v in [*PARTS[s], "none"]]
cases += [(f"{k}={v}", {"overrides": {k: v}}) for k, (_, allowed, _h) in config.CHOICES.items() for v in allowed]
cases += [(f"{k}={v}", {"overrides": {k: v}}) for k, (_, lo, hi, _h) in config.NUMBERS.items() for v in (lo, hi)]
cases += [("bohi on a hira blade", {"overrides": {"bohi": True, "blade": "hira"}})]

failed = 0
for label, kwargs in cases:
    try:
        spec = config.resolve(**kwargs)
        built = build.build(spec)
        empty = [slot for slot, col in built.items() if not col.objects]
        assert not empty, f"empty parts: {empty}"
    except Exception as err:  # report every failure, not just the first
        failed += 1
        print(f"FAIL {label}: {err!r}")

for label, bad in (("unknown variant", {"tsuba": "nope"}), ("out of range", {"length": 5}),
                   ("bad colour", {"ito_color": "red"}), ("unknown key", {"wat": 1})):
    try:
        config.resolve(overrides=bad)
        failed += 1
        print(f"FAIL {label}: accepted {bad}")
    except ValueError:
        pass

print(f"SMOKE: {len(cases) + 4 - failed}/{len(cases) + 4} passed")
if failed:
    sys.exit(1)
