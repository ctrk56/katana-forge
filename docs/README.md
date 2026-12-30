# Web builder

A single static page: `index.html`, `manifest.json` and one `.glb` per part in `parts/`.
No build step and no server code.

**Publish:** GitHub repository **Settings → Pages → Deploy from a branch → `main` / `docs`**.

**Run locally:**

```sh
python3 -m http.server -d docs 8000
```

**After changing a part**, rebuild from the project folder:

```sh
blender -b --python-exit-code 1 -P tools/export_web.py
```
