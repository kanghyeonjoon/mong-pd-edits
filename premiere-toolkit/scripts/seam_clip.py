"""Every A1 voice seam where the source jumps, checked on the clean (Adobe Podcast) voice for a clipped word: sound in
the source just before a piece's in point (its first sound may be cut) or just after its out point (its last sound
may be cut). Read only. Prints the level (dB under the speech median) of the 60 ms outside each edge.

Usage: asr-venv python seam_clip.py
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402

VOICE = "/Volumes/Untitled/client/기획안12/편집/Assets/Voice/A396_voice_AdobePodcast.wav"
SR = 16000


def main():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", VOICE, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    db = 10 * np.log10(np.array([float((x[k:k + 160] ** 2).mean()) + 1e-10 for k in range(0, len(x) - 160, 160)]))
    med = float(np.median(db[db > -50]))
    a1 = json.load(open(os.path.join(W, "work", "a1_live.json"), encoding="utf-8"))
    off = cams.FILES["A396"][1]

    def lvl(t0, t1):
        return float(db[max(0, int(t0 * 100)):int(t1 * 100)].max(initial=-120)) - med

    def tc(f):
        return f"{int(f / 25 // 60)}:{f / 25 % 60:05.2f}"
    print(f"speech median {med:.1f} dB; flagged when the 60 ms outside an edge is within 22 dB of it")
    for (n0, a0, b0, i0), (n1, a1_, b1, i1) in zip(a1, a1[1:]):
        o0 = i0 + (b0 - a0) / 25
        if abs(o0 - i1) < 0.03:
            continue
        end_out, end_in = lvl(o0, o0 + 0.06), lvl(o0 - 0.04, o0)
        beg_out, beg_in = lvl(i1 - 0.06, i1), lvl(i1, i1 + 0.04)
        flag = []
        if end_out > -22 and end_in > -22:
            flag.append("end of %s in sound" % n0)
        if beg_out > -22 and beg_in > -22:
            flag.append("start of %s in sound" % n1)
        if flag:
            print(f"{tc(b0)} {n0}->{n1} src {o0 + off:.2f}->{i1 + off:.2f}: end {end_in:+.0f}/{end_out:+.0f}, "
                  f"start {beg_out:+.0f}/{beg_in:+.0f} dB  " + "; ".join(flag))


if __name__ == "__main__":
    main()
