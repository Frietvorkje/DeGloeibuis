"""Makes a short loop of radio static ('ruis') to play between stations."""
from __future__ import annotations

import math
import os
import random
import sys
import tempfile
import wave
from array import array


def ensure_static_wav(path: str | None = None, seconds: float = 4.0, rate: int = 22_050) -> str:
    path = path or os.path.join(tempfile.gettempdir(), "etherpiraat_ruis_v1.wav")
    if os.path.isfile(path) and os.path.getsize(path) > 1000:
        return path

    rnd = random.Random(1978)
    samples = array("h")
    lowpass = 0.0
    crackle = 0.0
    for i in range(int(seconds * rate)):
        t = i / rate
        white = rnd.uniform(-1.0, 1.0)
        lowpass += 0.30 * (white - lowpass)               # warm hiss
        if rnd.random() < 0.0006:                          # occasional crackle
            crackle = rnd.choice((-1.0, 1.0)) * rnd.uniform(0.4, 0.9)
        crackle *= 0.86
        # slow fading, with whole cycles in the loop so it repeats without a seam
        flutter = 0.85 + 0.15 * math.sin(2 * math.pi * 0.75 * t) * math.sin(2 * math.pi * 3.25 * t)
        value = (0.75 * lowpass + 0.18 * white) * flutter + crackle
        samples.append(int(max(-1.0, min(1.0, value)) * 22_000))

    if sys.byteorder == "big":
        samples.byteswap()
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(samples.tobytes())
    os.replace(tmp, path)
    return path
