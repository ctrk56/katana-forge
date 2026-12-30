# Tools

Run these from the project folder.

| Script | What it does |
|---|---|
| `export_web.py` | rebuilds the parts used by the web builder |
| `showcase.py` | renders the guard, ornament and line-up pictures |
| `promo/audio.py` | narration and music for the vertical video |
| `promo/render.py` | renders the video |

```sh
blender -b --python-exit-code 1 -P tools/export_web.py
```

```sh
blender -b --python-exit-code 1 -P tools/showcase.py
```

The promo scripts also need `ffmpeg`, `numpy`, `mlx-audio` and a cached Kokoro-82M model (Apple silicon).
Run `audio.py` with Python first, then `render.py` with Blender.
