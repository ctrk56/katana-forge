# Contributing

New guards, wraps, ornaments, inlays and presets are very welcome.

1. Add a part: write a function with `@part("slot", "name", "one line of help")`.
   Start from `examples/star_tsuba.py`.
2. Add a preset: a JSON file in `presets/` with only the options you change.
3. Check it: `blender -b --python-exit-code 1 -P tests/smoke.py` must pass.
4. For the web builder: `blender -b --python-exit-code 1 -P tools/export_web.py`.
5. Send a pull request with a render.

Only submit designs that are your own. Please do not add crests, logos or guards
copied from games, films, anime or a living maker.
