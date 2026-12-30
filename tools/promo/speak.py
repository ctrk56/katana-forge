"""Speak script.json with a locally cached Kokoro model, from phonemes.

Each line carries its pronunciation ("ph"), so no text-to-phoneme package is needed.
    python tools/promo/speak.py        # needs mlx-audio and the cached Kokoro-82M model
"""
import glob
import json
import os
import wave

import mlx.core as mx
import numpy as np
from mlx_audio.tts.utils import load_model

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL = "mlx-community/Kokoro-82M-bf16"
# language: (voice, phoneme field in script.json, speed)
VOICES = {"en": ("bm_george", "ph", 0.95), "ja": ("jm_kumo", "ja_ph", 1.0)}
SNAPSHOT = glob.glob(os.path.expanduser(
    "~/.cache/huggingface/hub/models--mlx-community--Kokoro-82M-bf16/snapshots/*"))[0]

model = load_model(MODEL)
os.makedirs(os.path.join(ROOT, "video", "audio"), exist_ok=True)
with open(os.path.join(ROOT, "tools", "promo", "script.json"), encoding="utf-8") as fh:
    lines = json.load(fh)
for lang, (name, field, speed) in VOICES.items():
    voice = next(iter(mx.load(os.path.join(SNAPSHOT, "voices", name + ".safetensors")).values()))
    for line in lines:
        ph = line[field]
        missing = sorted({c for c in ph if c not in model.vocab})
        assert not missing, f"{lang} {line['id']}: unknown phonemes {missing}"
        audio = model(ph, voice[len(ph) - 1], speed=speed)
        samples = (np.clip(np.array(audio).ravel(), -1, 1) * 32767).astype(np.int16)
        with wave.open(os.path.join(ROOT, "video", "audio", f"{line['id']}_{lang}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            w.writeframes(samples.tobytes())
        print(lang, line["id"], round(len(samples) / 24000, 2), "s")
