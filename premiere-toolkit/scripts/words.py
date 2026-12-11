"""Merge A-camera ASR words onto the master timeline T (1S7A camera time) and
label each word's speaker from voice pitch (male ~ 원장A, female ~ 원장B).

Usage: words.py  -> writes analysis/words.json and analysis/utterances.txt
"""
import json
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
# ref_time(T) = source_time + offset   (cams.FILES)
SOURCES = {k: off for k, off, _ in cams.mic_sources()}


def load(path):
    with wave.open(path, "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0


def pitch_track(x, hop=160, win=640, fmin=70, fmax=400):
    """Return (times, f0, rms) per 10 ms frame; f0=0 when unvoiced."""
    n = (len(x) - win) // hop
    lag_min, lag_max = SR // fmax, SR // fmin
    times = np.arange(n) * hop / SR + win / (2 * SR)
    f0 = np.zeros(n, dtype=np.float32)
    rms = np.zeros(n, dtype=np.float32)
    # simple band-limit to speech
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec[(f < 60) | (f > 1000)] = 0
    y = np.fft.irfft(spec, len(x)).astype(np.float32)
    idx = np.arange(win)[None, :] + (np.arange(n) * hop)[:, None]
    window = np.hanning(win).astype(np.float32)
    for c0 in range(0, n, 4000):
        fr = y[idx[c0:c0 + 4000]]
        rms[c0:c0 + 4000] = np.sqrt((fr ** 2).mean(axis=1))
        fr = (fr - fr.mean(axis=1, keepdims=True)) * window
        ps = np.abs(np.fft.rfft(fr, 2048, axis=1)) ** 2
        ac = np.fft.irfft(ps, 2048, axis=1)[:, :lag_max]
        norm = ac[:, :1] + 1e-12
        seg = ac[:, lag_min:lag_max] / norm
        k = np.argmax(seg, axis=1)
        peak = seg[np.arange(len(k)), k]
        ok = (peak > 0.45) & (rms[c0:c0 + 4000] >= 0.004)
        f0[c0:c0 + 4000] = np.where(ok, SR / (lag_min + k), 0)
    return times, f0, rms


def main():
    words = []
    for key, off in SOURCES.items():
        asr = json.load(open(os.path.join(W, "asr", key + ".json"), encoding="utf-8"))
        x = load(os.path.join(W, "audio", key + "_16k.wav"))
        cache = os.path.join(W, "analysis", key + "_pitch.npz")
        if os.path.exists(cache):
            z = np.load(cache)
            times, f0, rms = z["times"], z["f0"], z["rms"]
        else:
            times, f0, rms = pitch_track(x)
            np.savez(cache, times=times, f0=f0, rms=rms)
        for si, s in enumerate(asr["segments"]):
            for w in s["words"]:
                m = (times >= w["start"]) & (times <= w["end"])
                v = f0[m]
                v = v[(v > 0)]
                med = float(np.median(v)) if len(v) >= 3 else 0.0
                words.append({
                    "src": key, "s": w["start"], "e": w["end"],
                    "T0": round(w["start"] + off, 3), "T1": round(w["end"] + off, 3),
                    "w": w["word"], "p": w["p"], "seg": si, "f0": round(med, 1),
                    "rms": round(float(rms[m].mean()) if m.any() else 0.0, 4),
                })
    words.sort(key=lambda r: r["T0"])
    # Speakers change at pauses: group words split by gaps >= 0.25 s and judge
    # each chunk by the median pitch of all its voiced frames.
    tracks = {}
    for key in SOURCES:
        z = np.load(os.path.join(W, "analysis", key + "_pitch.npz"))
        tracks[key] = (z["times"], z["f0"])
    chunks, cur = [], []
    for r in words:
        if cur and (r["src"] != cur[-1]["src"] or r["s"] - cur[-1]["e"] >= 0.25):
            chunks.append(cur)
            cur = []
        cur.append(r)
    if cur:
        chunks.append(cur)
    labels = []
    for ch in chunks:
        times, f0 = tracks[ch[0]["src"]]
        m = (times >= ch[0]["s"]) & (times <= ch[-1]["e"])
        v = f0[m]
        v = v[v > 0]
        med = float(np.median(v)) if len(v) else 0.0
        sure = len(v) >= 8 and (med < 150 or med > 185)
        labels.append(["F" if med >= 167 else "M", med, sure, len(v)])
    # unsure chunks follow the nearer sure neighbour in time
    for i, (lab, med, sure, nv) in enumerate(labels):
        if sure:
            continue
        prev = next((j for j in range(i - 1, -1, -1) if labels[j][2]), None)
        nxt = next((j for j in range(i + 1, len(labels)) if labels[j][2]), None)
        cands = []
        if prev is not None:
            cands.append((chunks[i][0]["T0"] - chunks[prev][-1]["T1"], labels[prev][0]))
        if nxt is not None:
            cands.append((chunks[nxt][0]["T0"] - chunks[i][-1]["T1"], labels[nxt][0]))
        if cands and nv < 8:
            labels[i][0] = min(cands)[1]
    for ch, lab in zip(chunks, labels):
        for r in ch:
            r["spk"] = lab[0]
            r["chunk_f0"] = round(lab[1], 1)
    json.dump(words, open(os.path.join(W, "analysis", "words.json"), "w", encoding="utf-8"), ensure_ascii=False)
    # utterances: break on speaker change or pause > 0.9 s
    lines, cur = [], None
    for r in words:
        if cur and (r["spk"] != cur["spk"] or r["T0"] - cur["T1"] > 0.9 or r["src"] != cur["src"]):
            lines.append(cur)
            cur = None
        if not cur:
            cur = {"spk": r["spk"], "T0": r["T0"], "T1": r["T1"], "src": r["src"], "s": r["s"], "txt": r["w"], "f0": [r["f0"]]}
        else:
            cur["T1"] = r["T1"]
            cur["txt"] += r["w"]
            cur["f0"].append(r["f0"])
    if cur:
        lines.append(cur)
    with open(os.path.join(W, "analysis", "utterances.txt"), "w", encoding="utf-8") as f:
        for u in lines:
            v = [x for x in u["f0"] if x > 0]
            f.write("%s %8.2f-%8.2f [%s %7.2f] f0=%3.0f %s\n" % (
                u["spk"], u["T0"], u["T1"], u["src"], u["s"], np.median(v) if v else 0, u["txt"].strip()))
    print(len(words), "words,", len(lines), "utterances")


if __name__ == "__main__":
    main()
