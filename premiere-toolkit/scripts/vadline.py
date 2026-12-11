"""Speech on the main mic as one character per 0.1 s over stretches of master time.

Usage: vadline.py T0 T1 [T0 T1 ...]   '#' speech (Silero > 0.5), '+' maybe (> 0.25), '.' quiet but audible, ' ' silent
"""
import os
import sys
import wave

import numpy as np
from faster_whisper.vad import get_vad_model

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
_aud = {}


def load(key):
    if key not in _aud:
        with wave.open(os.path.join(W, "audio", key + "_16k.wav"), "rb") as w:
            _aud[key] = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
    return _aud[key]


def main():
    model = get_vad_model()
    args = [float(a) for a in sys.argv[1:]]
    for i in range(0, len(args), 2):
        T0, T1 = args[i], args[i + 1]
        key, off = cams.mic_for(T0)
        x = load(key)
        a = int((T0 - 1.0 - off) * SR)
        seg = x[max(0, a):int((T1 - off) * SR)]
        seg = seg[:len(seg) // 512 * 512]
        p = model(seg).reshape(-1)
        t = (max(0, a) / SR + off) + np.arange(len(p)) * 512 / SR
        out = []
        for k in np.arange(T0, T1, 0.1):
            m = (t >= k) & (t < k + 0.1)
            pk = p[m].max() if m.any() else 0
            s0 = int((k - off) * SR)
            lv = 20 * np.log10(np.sqrt((x[s0:s0 + 1600] ** 2).mean()) + 1e-10)
            out.append("#" if pk > 0.5 else "+" if pk > 0.25 else "." if lv > -45 else " ")
        line = "".join(out)
        print(f"T {T0:8.1f} |" + "|".join(line[j:j + 10] for j in range(0, len(line), 10)) + "|")


if __name__ == "__main__":
    main()
