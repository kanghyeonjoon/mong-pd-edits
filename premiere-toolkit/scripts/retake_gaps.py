"""gaps.py EPDIR: speech the VAD hears but no ASR word covers (hidden retakes / talk), and words stretched over > 1.3 s."""
import json, os, sys, wave
import numpy as np
from faster_whisper.vad import VadOptions, get_speech_timestamps
ep = sys.argv[1]
words = json.load(open(os.path.join(ep, "analysis", "words.json"), encoding="utf-8"))
key = words[0]["src"]
w = wave.open(os.path.join(ep, "audio", key + "_16k.wav")); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
vad = get_speech_timestamps(x, VadOptions(threshold=0.5, min_speech_duration_ms=150, min_silence_duration_ms=200, speech_pad_ms=0))
cov = np.zeros(int(len(x) / 1600) + 2, bool)   # 0.1 s cells covered by a word (not stretched)
for r in words:
    if r["e"] - r["s"] <= 1.3:
        cov[int(r["s"] * 10):int(r["e"] * 10) + 1] = True
flag = []
for v in vad:
    a, b = v["start"] / 16000, v["end"] / 16000
    cells = np.arange(int(a * 10), int(b * 10))
    un = cells[~cov[cells]]
    if len(un) >= 8:   # 0.8 s or more of speech with no word
        runs, s = [], un[0]
        for p, q in zip(un, un[1:]):
            if q != p + 1:
                runs.append((s, p)); s = q
        runs.append((s, un[-1]))
        for s, e in runs:
            if e - s >= 7:
                flag.append((s / 10, (e + 1) / 10))
long = [(r["s"], r["e"], r["w"].strip()) for r in words if r["e"] - r["s"] > 1.3]
print("speech without words:", " ".join(f"{a:.1f}-{b:.1f}" for a, b in flag))
print("stretched words:", " ".join(f"{a:.1f}-{b:.1f}:{t}" for a, b, t in long))
