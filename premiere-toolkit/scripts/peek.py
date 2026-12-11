"""Re-transcribe short windows of the master timeline without VAD and print
word timings plus a 100 ms energy/pitch strip, to place cut points safely.

Usage: peek.py T0 T1 [T0 T1 ...]
"""
import os
import sys
import wave

import numpy as np
from faster_whisper import WhisperModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
SOURCES = cams.mic_sources()
MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"


def load(path):
    with wave.open(path, "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0


def main():
    args = [float(a) for a in sys.argv[1:]]
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=True)
    audio = {k: load(os.path.join(W, "audio", k + "_16k.wav")) for k, _, _ in SOURCES}
    pitch = {k: np.load(os.path.join(W, "analysis", k + "_pitch.npz")) for k, _, _ in SOURCES}
    for i in range(0, len(args), 2):
        t0, t1 = args[i], args[i + 1]
        src = next(k for k, off, dur in SOURCES if 0 <= t0 - off <= dur)
        off = dict((k, o) for k, o, _ in SOURCES)[src]
        a, b = int((t0 - off) * SR), int((t1 - off) * SR)
        x = audio[src][a:b]
        segs, _ = model.transcribe(x, language="ko", beam_size=5, word_timestamps=True,
                                   vad_filter=False, condition_on_previous_text=False)
        print(f"=== T {t0:.2f}-{t1:.2f} ({src})")
        for s in segs:
            print("   " + "  ".join(f"{t0 + w.start:.2f}-{t0 + w.end:.2f}:{w.word.strip()}" for w in s.words))
        z = pitch[src]
        times, f0, rms = z["times"] + off, z["f0"], z["rms"]
        strip = []
        for t in np.arange(t0, t1, 0.1):
            m = (times >= t) & (times < t + 0.1)
            e = rms[m].mean() if m.any() else 0
            v = f0[m]
            v = v[v > 0]
            ch = " " if e < 0.004 else ("." if e < 0.012 else ("o" if e < 0.04 else "O"))
            if len(v):
                ch = ch.upper() if np.median(v) >= 167 else ch
                ch = {"o": "m", "O": "M", ".": ",", " ": " "}.get(ch, ch) if np.median(v) < 167 else {"o": "f", "O": "F", ".": ";"}.get(ch.lower(), ch)
            strip.append(ch)
        print("   energy/pitch per 0.1s (m/M=low voice, f/F=high voice, ./o/O=unvoiced, space=quiet):")
        for k in range(0, len(strip), 50):
            print(f"   {t0 + k / 10:8.1f} |" + "".join(strip[k:k + 50]) + "|")


if __name__ == "__main__":
    main()
