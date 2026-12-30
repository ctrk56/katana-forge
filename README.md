<h1 align="center">⚔️ Katana Forge</h1>
<h4 align="center">A modular, scriptable katana for Blender. Swap any part and forge one of your own.</h4>

<p align="center">
<img src="https://img.shields.io/badge/license-MIT-green">
<img src="https://img.shields.io/badge/Blender-5.x-orange">
<img src="https://img.shields.io/badge/contributions-welcome-brightgreen">
</p>

<p align="center">
<a href="https://ctrk56.github.io/katana-forge/"><b>▶ Try the web builder</b></a>
</p>

<p align="center">
<a href="#quick-start">Quick start</a> •
<a href="#web-builder">Web builder</a> •
<a href="#usage">Usage</a> •
<a href="#parts">Parts</a> •
<a href="#presets">Presets</a> •
<a href="#make-your-own-part">Your own part</a> •
<a href="#3d-printing-and-export">Export</a> •
<a href="#troubleshooting">Troubleshooting</a>
</p>

![Monsoon parts breakdown](docs/images/breakdown.png)

# Features

- **13 swappable parts**, each its own collection, file and function
- **Built from code**: no hand modelling, no downloaded textures
- **Every seed is a different sword**: temper line, scratches, grain, hand-tied wrap
- **Shape controls**: blade length, curve, width, tip, fuller, handle length, guard size
- **Presets**: `monsoon` (signature), `classic`, `sakura`, `kuro`, `ronin`, `wakizashi`, `tanto`, `odachi`
- **Photoreal Cycles materials** and ready-made studio renders
- **Export** to `.blend`, `.glb` and per-part `.stl`
- **Web builder** that runs entirely in the browser

![Five styles](docs/images/lineup.png)

## Quick start

**No install:** open the [web builder](https://ctrk56.github.io/katana-forge/) and start mixing parts.

**In Blender**, for the photoreal version:

1. Install [Blender 5.x](https://www.blender.org/download/) (built and tested with 5.3.1). No add-ons or textures needed.
2. Get the code: press **Code → Download ZIP** on this page and unzip it, or run

   ```sh
   git clone https://github.com/ctrk56/katana-forge
   ```

3. Open a terminal in the `katana-forge` folder.
4. Tell the terminal where Blender is (once per terminal window):

   ```sh
   # macOS
   alias blender=/Applications/Blender.app/Contents/MacOS/Blender
   ```

   ```powershell
   # Windows PowerShell
   Set-Alias blender "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
   ```

5. Forge your first sword:

   ```sh
   blender -b --python-exit-code 1 -P forge.py -- -preset monsoon -seed 42 -render hero
   ```

6. Look in the `output/` folder: `hero.png` is the picture, `katana.blend` opens in Blender with one
   collection per part, and `katana.json` records the settings.

Rendering takes a few minutes, depending on your graphics card. For a quick test add `-samples 24 -size 800`.

## Web builder

[ctrk56.github.io/katana-forge](https://ctrk56.github.io/katana-forge/) runs entirely in your browser.

| To | Do this |
|---|---|
| Swap a part or colour | use the panel |
| Get a random sword | **Forge a unique one** |
| Take it apart | drag the bar from **Assembled** to **Disassembled** |
| Watch it come apart step by step | **Animate breakdown** |
| Move around | drag to pan, scroll to zoom |
| Turn it in 3D | **3D view**, then drag |
| Start over | **Reset view** |
| Keep your sword | **Copy link**, **Picture**, **3D file (.glb)** or **Blender config** |

To build it in photoreal quality, download **Blender config**, put `katana.json` in the `katana-forge` folder and run:

```sh
blender -b --python-exit-code 1 -P forge.py -- -config katana.json -render hero
```

The page previews with lighter browser materials. To run it on your own machine:

```sh
python3 -m http.server -d docs 8000
```

then open <http://localhost:8000>.

## Usage

```sh
blender -b --python-exit-code 1 -P forge.py -- -preset monsoon -seed 42 -render hero,exploded
```

```console
INPUT:
  -preset NAME      start from a preset
  -config FILE      JSON file of options (overrides the preset)
  -plugin FILE      Python file that adds your own parts

PARTS (a variant name, or none):
  -blade -habaki -seppa -tsuba -fuchi -tsuka -ito -menuki -mekugi -kashira -saya -kurikata -sageo

SHAPE (millimetres):
  -length  -handle  -width  -sori  -guard  -seed
  -kissaki ko|chu|o        -hamon tide|suguha|notare|gunome|choji        -bohi

COLOURS (#rrggbb):
  -ito-color -saya-color -accent-color -sageo-color -fitting-color -iron-color -same-color

OUTPUT:
  -o DIR            where to write (default: output)
  -export LIST      blend,glb,stl or none
  -render LIST      full,exploded,hero
  -samples N        render quality      -size PX    render width

INFO:
  -list  -version  -silent  -h
```

Settings are layered: defaults, then preset, then `-config`, then flags. Every run also writes
`katana.json`, so you can rebuild exactly the same sword later.

## Parts

| Slot | What it is | Variants |
|---|---|---|
| `blade` | blade and tang | shinogi, hira |
| `habaki` | blade collar | plain, double |
| `seppa` | spacers | pair |
| `tsuba` | guard | monsoon, wind, maru, mokko, kaku, spoke |
| `fuchi` | handle collar | banded |
| `tsuka` | handle core and ray skin | samegawa |
| `ito` | handle wrap | hineri, katate |
| `menuki` | ornaments | drop, feather, mon |
| `mekugi` | peg | bamboo |
| `kashira` | pommel | dome, flat |
| `saya` | scabbard | rain, wind, plain |
| `kurikata` | cord knob | horn |
| `sageo` | cord | bow, coil |

![Guards](docs/images/guards.png)
![Ornaments](docs/images/ornaments.png)

## Presets

| Preset | Look |
|---|---|
| `monsoon` | the signature style: rain, waves, copper and deep teal |
| `classic` | red and indigo |
| `sakura` | blossom pink with silver fittings |
| `kuro` | all black with copper |
| `ronin` | worn, plain and practical |
| `wakizashi` | short companion sword |
| `tanto` | dagger with a flat blade |
| `odachi` | oversized field sword |

A preset is a small JSON file. See [presets/](presets/) to add your own.

## Make your own part

```python
import math
from katanaforge.parts.tsuba import plate, ring
from katanaforge.registry import part

@part("tsuba", "star", "five point star")
def star(ctx):
    r = ctx.guard
    plate(ctx, ring(r, r, shape=lambda t: 0.72 + 0.28 * abs(math.cos(2.5 * (t - math.pi / 2))) ** 3))
```

```sh
blender -b -P forge.py -- -plugin examples/star_tsuba.py -tsuba star -render exploded
```

## 3D printing and export

- `-export stl` writes one file per part, in millimetres, and reports whether each mesh is closed.
  It has not been test printed. Cords and tassel threads are thinner than most printers can manage, and
  parts have no fitting clearances, so scale and adjust before printing.
- `-export glb` flattens materials to plain colours, because glTF cannot carry procedural textures.

## Troubleshooting

| Problem | Fix |
|---|---|
| `blender: command not found` | repeat step 4 of the quick start, or type Blender's full path |
| `error: unknown option` or `unknown preset` | run `-list` to see parts and presets, `-h` to see flags |
| Render is very slow | add `-samples 24 -size 800` |
| Web page is blank on your machine | serve it with `python3 -m http.server`; opening `index.html` as a file will not load the parts |

## Project layout

| Folder | What is in it |
|---|---|
| [`katanaforge/`](katanaforge/) | the builder and every part |
| [`presets/`](presets/) | ready-made styles |
| [`examples/`](examples/) | a custom guard to copy |
| [`tools/`](tools/) | web export, README pictures, promo video |
| [`docs/`](docs/) | the web builder (GitHub Pages) |
| [`tests/`](tests/) | checks |

## Tests

```sh
blender -b --python-exit-code 1 -P tests/smoke.py
```

## Promo video

`tools/promo/` makes the vertical assembly video (English and Japanese narration, original score).
It additionally needs `ffmpeg`, `numpy`, `mlx-audio` and a locally cached Kokoro-82M model (Apple silicon):

```sh
python tools/promo/audio.py          # narration and music
blender -b --python-exit-code 1 -P tools/promo/render.py
```

## Notes

- A display model for art, games and props. It is not a guide to making a real blade.
- The page layout is inspired by the README of [projectdiscovery/katana](https://github.com/projectdiscovery/katana),
  an unrelated web crawler.

## License

[MIT](LICENSE)
