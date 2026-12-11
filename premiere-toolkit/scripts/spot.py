"""Speech probability (Silero VAD, 32 ms) and level (dB) on the main mic around a source time,
to place clean-cut points between words. Usage: spot.py T0 T1 [T0 T1 ...]
Each row: time, VAD probability as a bar, level."""
import os
import sys
import wave

import numpy as np
from faster_whisper.vad import get_vad_model

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
SOURCES = cams.mic_sources()


def load(name):
    with wave.open(os.path.join(W, "audio", name + "_16k.wav"), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def main():
    model = get_vad_model()
    aud = {k: load(k) for k, _, _ in SOURCES}
    args = [float(a) for a in sys.argv[1:]]
    for i in range(0, len(args), 2):
        T0, T1 = args[i], args[i + 1]
        key, off = next((k, o) for k, o, d in SOURCES if 0 <= T0 - o <= d)
        pre = 1.0  # warm up the VAD state
        a = int((T0 - pre - off) * SR)
        b = int((T1 - off) * SR)
        x = aud[key][a:b]
        x = x[:len(x) // 512 * 512]
        p = model(x).reshape(-1)
        print(f"=== T {T0:.2f}-{T1:.2f} ({key})  (# = speech prob, number = dB)")
        for j in range(len(p)):
            t = T0 - pre + j * 512 / SR
            if t < T0:
                continue
            seg = x[j * 512:(j + 1) * 512]
            dbv = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-10)
            print(f"   {t:8.3f} {'#' * int(p[j] * 20):20s} {p[j]:.2f} {dbv:6.1f}")


if __name__ == "__main__":
    main()
