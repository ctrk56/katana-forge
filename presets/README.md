# Presets

A preset is a JSON file holding only the options that differ from the default.

1. Copy one, for example `kuro.json`, to `mine.json`.
2. Edit it. Every flag listed by `forge.py -- -h` works as a key, with `-` written as `_`
   (`-ito-color` becomes `"ito_color"`).
3. Run it from the project folder:

```sh
blender -b --python-exit-code 1 -P forge.py -- -preset mine -render hero
```

```json
{"_about": "Green wrap, big tip.", "ito_color": "#1f4d33", "kissaki": "o", "tsuba": "mokko"}
```
