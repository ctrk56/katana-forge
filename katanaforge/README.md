# The builder

| File | Job |
|---|---|
| `registry.py` | the list of slots, and the `@part` decorator |
| `config.py` | options, limits, default colours; merges presets, JSON and flags |
| `parts/` | one function per part variant |
| `materials.py` | procedural steel, lacquer, silk, ray skin, bamboo |
| `mesh.py` | shared geometry helpers |
| `build.py` | runs the chosen parts, one Blender collection each |
| `scene.py` | studio lights, camera, renders |
| `export.py` | `.blend`, `.glb`, `.stl` |

The sword lies along +X. To add a part, see the [main README](../README.md#make-your-own-part).
