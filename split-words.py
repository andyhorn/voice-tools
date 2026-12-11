#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Split a recording of "START up down left right END" into up/down/left/right.wav.

Usage: split-words.py RECORDING.wav OUTDIR MIN_GAP_SECONDS   (try 0.12, lower if it finds too few pauses)
"""
import sys, wave
import numpy as np

src, outdir, min_gap = sys.argv[1], sys.argv[2], float(sys.argv[3])
WORDS = ["up", "down", "left", "right"]
w = wave.open(src); sr = w.getframerate()
audio = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32767

frame = 0.01; n = int(sr * frame); frames = len(audio) // n
rms = np.sqrt((audio[: frames * n].reshape(frames, n) ** 2).mean(axis=1))
voiced = rms > max(rms.max() * 0.06, 1e-4)
segs, start, silent = [], None, 0
for i, v in enumerate(voiced):
    if v:
        if start is None: start = i
        silent = 0
    elif start is not None:
        silent += 1
        if silent * frame >= min_gap:
            segs.append((start * n, (i - silent + 1) * n)); start, silent = None, 0
if start is not None: segs.append((start * n, frames * n))
segs = [(a, b) for a, b in segs if (b - a) / sr > 0.08]
print(f"{len(segs)} segments: " + ", ".join(f"{a/sr:.2f}-{b/sr:.2f}s" for a, b in segs))
if len(segs) != 6:
    sys.exit("expected 6 segments (START, 4 words, END)")

pad = int(0.05 * sr)
clips = [audio[max(0, a - pad): b + pad].copy() for a, b in segs[1:5]]
target = np.mean([np.sqrt((c ** 2).mean()) for c in clips])
for word, c in zip(WORDS, clips):
    c *= target / np.sqrt((c ** 2).mean())
    fade = int(0.01 * sr); c[:fade] *= np.linspace(0, 1, fade); c[-fade:] *= np.linspace(1, 0, fade)
    with wave.open(f"{outdir}/{word}.wav", "wb") as o:
        o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
        o.writeframes((np.clip(c, -1, 1) * 32767).astype(np.int16).tobytes())
    print(f"{word}.wav {len(c)/sr:.2f}s")
