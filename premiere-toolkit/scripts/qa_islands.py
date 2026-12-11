"""Check every cut of the edit plan against the main mic's speech detector: an island that starts or ends inside
speech clips a word (or lets a word of a dropped take in). Prints the suspicious ones for a look with peek.py.

Usage: qa_islands.py   (after build_plan.py)
"""
import json
import os
import sys
import wave

import numpy as np
from faster_whisper.vad import get_vad_model

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000


def main():
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    model = get_vad_model()
    prob = {}
    for key, off, _ in cams.mic_sources():
        with wave.open(os.path.join(W, "audio", key + "_16k.wav"), "rb") as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
        x = x[:len(x) // 512 * 512]
        prob[key] = (off, model(x).reshape(-1))
    hop = 512 / SR

    def p_at(T0, T1):
        key, off = cams.mic_for(min(max(T0, 0), 1e9))
        o, p = prob[key]
        a, b = int((T0 - o) / hop), int((T1 - o) / hop) + 1
        return p[max(0, a):max(0, b)]

    pcm = {}
    for key, off, _ in cams.mic_sources():
        with wave.open(os.path.join(W, "audio", key + "_16k.wav"), "rb") as w:
            pcm[key] = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0

    def level(T):
        key, off = cams.mic_for(T)
        k = int((T - off) * SR)
        return 20 * np.log10(np.sqrt((pcm[key][k:k + 800] ** 2).mean()) + 1e-9)

    isl = plan["islands"]
    words = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
    bad = 0
    for i, s in enumerate(isl):
        prev = isl[i - 1] if i else None
        nxt = isl[i + 1] if i + 1 < len(isl) else None
        joined_prev = prev is not None and abs(prev["src1"] - s["src0"]) < 0.02
        joined_next = nxt is not None and abs(nxt["src0"] - s["src1"]) < 0.02
        msg = []
        if not joined_prev:
            head = p_at(s["src0"], s["src0"] + 0.06)
            before = p_at(s["src0"] - 0.25, s["src0"])
            if len(head) and head.max() > 0.6 and len(before) and before.max() > 0.6:
                msg.append(f"starts inside speech (before {before.max():.2f})")
        if not joined_next and nxt is not None:
            tail = p_at(s["src1"] - 0.06, s["src1"])
            after = p_at(s["src1"], s["src1"] + 0.25)
            if len(tail) and tail.max() > 0.6 and len(after) and after.max() > 0.6:
                msg.append(f"ends inside speech (after {after.max():.2f})")
        if msg:
            bad += 1
            near = [w for w in words if s["src1"] - 1.2 < w["T0"] < s["src1"] + 1.0 or s["src0"] - 1.0 < w["T1"] < s["src0"] + 1.2]
            print(f"island {i:3d} t={s['t0']:7.2f}-{s['t1']:7.2f} src {s['src0']:8.2f}-{s['src1']:8.2f}: " + "; ".join(msg))
            print("      " + " ".join(f"{w['T0']:.2f}{w['w'].strip()}" for w in near))
            for side, at in (("end", s["src1"]), ("start", s["src0"])):
                if side + "s inside" in "; ".join(msg):
                    print(f"      level around the {side} (50 ms steps, | = cut): "
                          + " ".join(f"{level(t):.0f}" for t in np.arange(at - 0.4, at, 0.05)) + " | "
                          + " ".join(f"{level(t):.0f}" for t in np.arange(at, at + 0.4, 0.05)))
    print(f"{bad} of {len(isl)} islands to look at")


if __name__ == "__main__":
    main()
