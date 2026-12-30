"""Narration (Kokoro, local) and an original score, mixed to video/audio/mix_en.wav and mix_ja.wav.

    python tools/promo/audio.py          # needs numpy, mlx-audio and ffmpeg
Writes video/timeline.json, which render.py follows.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "video")
RATE = 48000
REVEAL = 9.0      # seconds of music-only dramatic reveal at the end


def speak(line, lang):
    path = os.path.join(OUT, "audio", f"{line['id']}_{lang}.wav")
    if not os.path.exists(path):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "promo", "speak.py")],
                       check=True, env={**os.environ, "HF_HUB_OFFLINE": "1"})
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1",
                          "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def t(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def env(n, attack, release):
    e = np.ones(n)
    a, r = min(n, int(attack * RATE)), min(n, int(release * RATE))
    e[:a] *= np.linspace(0, 1, a)
    e[n - r:] *= np.linspace(1, 0, r)
    return e


def place(track, sound, at, gain=1.0):
    i = max(0, int(at * RATE))
    j = min(len(track), i + len(sound))
    track[i:j] += sound[:j - i] * gain


def drum(seconds=1.4, f=52.0, seed=1):
    x = t(seconds)
    sweep = f * (1 + 1.6 * np.exp(-x * 30))
    body = np.sin(2 * np.pi * np.cumsum(sweep) / RATE) * np.exp(-x * 3.6)
    skin = np.random.default_rng(seed).normal(0, 1, len(x))
    skin = np.convolve(skin, np.ones(60) / 60, "same") * np.exp(-x * 24)
    return body + skin * 1.6


def pad(freqs, seconds, attack=2.0, release=2.0):
    x = t(seconds)
    out = np.zeros_like(x)
    for f in freqs:
        for d in (-0.35, 0.0, 0.4):                       # detuned voices sound like a section
            for h, a in ((1, 1.0), (2, 0.35), (3, 0.16)):
                out += a * np.sin(2 * np.pi * (f * h + d) * x + h + d * 7)
    return out / (len(freqs) * 3) * env(len(x), attack, release)


def bell(f, seconds=2.5):
    x = t(seconds)
    return sum(a * np.sin(2 * np.pi * f * m * x) * np.exp(-x * d)
               for m, a, d in ((1, 1, 1.6), (2.76, 0.4, 3.0), (5.4, 0.18, 5.0))) / 1.6


def music(total, reveal_at):
    n = int(total * RATE)
    track = np.zeros(n)
    D, A, F, Bb, C = 73.42, 110.0, 87.31, 116.54, 130.81
    place(track, pad([D, A], reveal_at, 3.0, 0.6), 0, 0.16)
    scale = [293.66, 349.23, 392.0, 440.0, 523.25, 440.0, 392.0, 349.23]
    for i, at in enumerate(np.arange(1.0, reveal_at - 4, 3.2)):     # sparse bell melody
        place(track, bell(scale[i % len(scale)]), at, 0.05)
    for i, at in enumerate(np.arange(4.0, reveal_at - 3.0, 1.6)):   # slow heartbeat drum
        place(track, drum(seed=i), at, 0.20)
    x = t(3.0)                                                      # riser into the reveal
    noise = np.random.default_rng(9).normal(0, 1, len(x))
    noise = noise - np.convolve(noise, np.ones(12) / 12, "same")
    rise = noise * (x / 3) ** 3 * 0.5 + np.sin(2 * np.pi * np.cumsum(90 + 520 * (x / 3) ** 2) / RATE) * (x / 3) ** 2
    place(track, rise * env(len(x), 0.1, 0.02), reveal_at - 3.0, 0.22)
    for i, at in enumerate(np.arange(reveal_at - 1.2, reveal_at - 0.1, 0.15)):
        place(track, drum(0.4, 70, i), at, 0.12 + i * 0.035)
    # the reveal: deep hit, then a wide minor chord that lifts
    place(track, drum(4.0, 36, 2), reveal_at + 0.25, 1.0)
    place(track, drum(3.0, 55, 3), reveal_at + 0.25, 0.6)
    place(track, bell(587.33, 5.0), reveal_at + 0.25, 0.22)
    left = total - reveal_at
    place(track, pad([D, A, D * 4, F * 4, A * 4], 3.6, 0.15, 0.8), reveal_at + 0.25, 0.5)
    place(track, pad([Bb, F * 2, Bb * 4, D * 8], 2.6, 0.4, 0.8), reveal_at + 3.5, 0.45)
    place(track, pad([D, A * 2, D * 4, A * 4, D * 8], left - 5.6, 0.4, 2.5), reveal_at + 5.6, 0.55)
    for at, g in ((3.5, 0.6), (5.6, 0.9)):
        place(track, drum(2.5, 44, 5), reveal_at + at, g)
    return track


def main():
    os.makedirs(os.path.join(OUT, "audio"), exist_ok=True)
    with open(os.path.join(ROOT, "tools", "promo", "script.json"), encoding="utf-8") as fh:
        lines = json.load(fh)
    voices = {lang: [speak(line, lang) for line in lines] for lang in ("en", "ja")}
    shots, at = [], 0.0
    for i, line in enumerate(lines):       # both languages share one picture, so fit the longer
        length = max(len(v[i]) for v in voices.values()) / RATE + (1.4 if line["id"] == "intro" else 0.7)
        if line["id"] in ("tsuka", "ito", "saya", "mix"):
            length += 0.6                                  # these have more moving parts
        shots.append({**line, "start": at, "length": length})
        at += length
    reveal_at, total = at, at + REVEAL
    shots.append({"id": "reveal", "title": "MONSOON", "sub": "katana forge", "start": reveal_at, "length": REVEAL})

    score = music(total, reveal_at)
    for lang, spoken in voices.items():
        speech = np.zeros(int(total * RATE))
        for shot, voice in zip(shots, spoken):
            place(speech, voice, shot["start"] + (0.7 if shot["id"] == "intro" else 0.25))
        speech *= 0.85 / max(1e-6, np.abs(speech).max())
        level = np.convolve(np.abs(speech), np.ones(9600) / 9600, "same")
        duck = 1 - 0.55 * np.clip(level / 0.05, 0, 1)      # music steps back while the voice talks
        mix = np.tanh((speech + score * duck) * 1.05)
        mix *= 0.93 / np.abs(mix).max()
        stereo = np.stack([mix, np.roll(mix, 190) * 0.5 + mix * 0.5], 1)
        with wave.open(os.path.join(OUT, "audio", f"mix_{lang}.wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((stereo * 32767).astype(np.int16).tobytes())
    with open(os.path.join(OUT, "timeline.json"), "w", encoding="utf-8") as fh:
        json.dump(shots, fh, indent=1)
    print(f"total {total:.1f}s", [(s["id"], round(s["length"], 1)) for s in shots])


if __name__ == "__main__":
    main()
