"""Where someone is speaking in the episode's Adobe Podcast voice file (A1's media), in that file's own seconds, cached
in work/voice_speech.json. 10 ms frames over D dB count as speech; gaps under 0.1 s are filled and blips under 0.05 s
dropped. Read only; used by face_sync.py to tell a pause from speech on the live timeline.

Usage: voice_speech.py [threshold dB, default -42]
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
OUT = os.path.join(W, "work", "voice_speech.json")


def voice_path():
    d = json.load(open(os.path.join(W, "premiere", "data", "step03_voice.json"), encoding="utf-8"))
    return d["rows"][0]["path"]


def main():
    """17편: every voice file of A1 (A440, A441), its runs put at master T (cams.FILES offset), one sorted list."""
    import cams
    th = float(sys.argv[1]) if len(sys.argv) > 1 else -42.0
    rows = json.load(open(os.path.join(W, "premiere", "data", "step03_voice.json"), encoding="utf-8"))["rows"]
    files = {}
    for r in rows:
        if r["tr"] == 0:
            key = next(k for k in cams.MIC if k in os.path.basename(r["path"]))
            files[r["path"]] = cams.FILES[key][1]
    allruns, total, secs = [], 0.0, 0.0
    for path, off in files.items():
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        n = len(x) // 160
        db = 10 * np.log10((x[:n * 160].reshape(n, 160) ** 2).mean(axis=1) + 1e-10)
        on = db > th
        runs, i = [], 0
        while i < n:
            if not on[i]:
                i += 1
                continue
            j = i
            while j < n and on[j]:
                j += 1
            if runs and i - runs[-1][1] < 10:
                runs[-1][1] = j
            else:
                runs.append([i, j])
            i = j
        allruns += [[round(a / 100 + off, 3), round(b / 100 + off, 3)] for a, b in runs if b - a >= 5]
        secs += n / 100
    allruns.sort()
    total = sum(b - a for a, b in allruns)
    json.dump({"files": files, "db": th, "T": True, "speech": allruns}, open(OUT, "w"))
    print(f"{len(allruns)} speech runs (master T), {total:.0f} s of {secs:.0f} s")


if __name__ == "__main__":
    main()
