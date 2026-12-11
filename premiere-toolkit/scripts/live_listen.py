"""Hear a stretch of the live timeline as it is edited now (read only): the A1 voice clips under it are joined from
the main-mic source, re-transcribed without VAD (word times), and printed on the timeline with the edit points,
the camera and photo clips and the captions over them.

Usage: live_listen.py f0 f1 [f0 f1 ...]   (timeline frames, 25 fps)
Needs work/a1_live.json and work/caption_live.json fresh (caption_polish.py's live_state or run_premiere.py).
"""
import json
import os
import sys
import wave

import numpy as np
from faster_whisper import WhisperModel

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402

SR = 16000
OFF = cams.FILES["A396"][1]
MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"


def tc(f):
    return f"{int(f / 25 // 60)}:{f / 25 % 60:05.2f}"


def main():
    nums = [int(a) for a in sys.argv[1:]]
    with wave.open(os.path.join(W, "audio", "A396_16k.wav"), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
    a1 = json.load(open(os.path.join(W, "work", "a1_live.json"), encoding="utf-8"))
    caps = json.load(open(os.path.join(W, "work", "caption_live.json"), encoding="utf-8"))
    census = json.load(open(os.path.join(W, "work", "census.json"), encoding="utf-8"))
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=True)
    for f0, f1 in zip(nums[::2], nums[1::2]):
        print(f"===== {tc(f0)} - {tc(f1)}  (frames {f0}-{f1})")
        pieces, where = [], []   # audio of the edit, and (timeline frame at its start, source second) per piece
        for name, a, b, i in a1:
            lo, hi = max(a, f0), min(b, f1)
            if hi <= lo:
                continue
            s0 = i + (lo - a) / 25
            seg = x[int(s0 * SR): int((s0 + (hi - lo) / 25) * SR)]
            where.append((sum(len(p) for p in pieces) / SR, lo, s0, name, hi))
            pieces.append(seg)
            print(f"  A1 {name} {tc(lo)}-{tc(hi)}  source T {s0 + OFF:.2f}-{s0 + OFF + (hi - lo) / 25:.2f}")
        if not pieces:
            continue
        audio = np.concatenate(pieces)
        segs, _ = model.transcribe(audio, language="ko", word_timestamps=True, vad_filter=False, beam_size=5,
                                   condition_on_previous_text=False)
        words = []
        for sg in segs:
            for wd in sg.words:
                words.append((wd.start, wd.end, wd.word.strip(), wd.probability))

        def to_frame(t):
            for k in range(len(where) - 1, -1, -1):
                if t >= where[k][0] - 1e-6:
                    return where[k][1] + (t - where[k][0]) * 25
            return f0
        line = []
        for t0, t1, wd, p in words:
            line.append(f"{tc(to_frame(t0))} {wd}{'?' if p < 0.5 else ''}")
        print("  heard: " + " | ".join(line))
        for t in range(len(census["v"])):
            for name, a, b in census["v"][t]:
                if b > f0 and a < f1 and t in (0, 1, 2, 3):
                    print(f"  V{t + 1} {name} {tc(a)}-{tc(b)}")
        for c in sorted(caps, key=lambda c: c["f0"]):
            if c["f1"] > f0 and c["f0"] < f1 and c.get("t") and c["tr"] in (7, 9, 16, 17):
                print(f"  cap V{c['tr'] + 1} {tc(c['f0'])}-{tc(c['f1'])} {c['t']}")


if __name__ == "__main__":
    main()
