"""Bring an Adobe Podcast "Enhance Speech" result back as a main-mic WAV the renderer can use.

  python enhance_import.py <enhanced file> <mic key>        e.g. ~/Downloads/기획안11_마이크.wav A395

Writes work/audio48/<key>_enhanced.wav: mono 48 kHz, lined up with work/audio48/<key>.wav (the file that was
uploaded) and at the same speech loudness over the parts the edit uses, so the music and sound effects sit
under it as before (render_preview.py --voice _enhanced).
Prints the offset found at several points (it must be one constant), the gain, how much quieter the pauses
got, and the places where the enhanced speech is much weaker than the original: a word Enhance may have
swallowed, to listen to.
"""
import json
import os
import re
import subprocess
import sys
import wave

import numpy as np

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

SR = 48000
HOP = 0.001     # envelope step for lining up (s)
FR = 0.05       # frame for the level checks (s)


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-map", "0:a:0", "-af", "aresample=48000:resampler=soxr",
                          "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def envelope(x):
    h = int(HOP * SR)
    n = len(x) // h
    e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(axis=1) + 1e-10)
    return np.log(e)


def lag_at(eo, ee, c, win=20.0, search=2.0):
    """Lag of the enhanced envelope against the original around c seconds (s, + = enhanced is late)."""
    a, b, s = int((c - win / 2) / HOP), int((c + win / 2) / HOP), int(search / HOP)
    x = eo[a:b] - eo[a:b].mean()
    best, score = 0, -1e9
    for k in range(-s, s + 1):
        y = ee[a + k:b + k]
        if len(y) < len(x):
            continue
        v = float(np.dot(x, y - y.mean()))
        if v > score:
            best, score = k, v
    return best * HOP


def loudness(x):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", "ebur128", "-f", "null", "-"], input=x.astype(np.float32).tobytes(), capture_output=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode())[-1])


def limit(x, db=-1.0):
    """Hold peaks under db dBFS (lookahead limiter, delay compensated, no make-up gain)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af",
                        f"alimiter=limit={10 ** (db / 20):.4f}:attack=5:release=50:level=false:latency=true",
                        "-f", "f32le", "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    y = np.frombuffer(r.stdout, np.float32)[:len(x)].copy()
    return np.pad(y, (0, len(x) - len(y)))


def frames_db(x):
    h = int(FR * SR)
    n = len(x) // h
    return 10 * np.log10((x[:n * h].reshape(n, h) ** 2).mean(axis=1) + 1e-12)


def mmss(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def main(enh_path, key):
    orig_path = os.path.join(W, "work", "audio48", key + ".wav")
    with wave.open(orig_path, "rb") as w:
        orig = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    enh = read(enh_path)
    print(f"original {len(orig) / SR:.3f}s, enhanced {len(enh) / SR:.3f}s")

    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    off = cams.FILES[key][1]
    used = [(isl, isl["src0"] - off, isl["src1"] - off) for isl in plan["islands"] if cams.mic_for(isl["src0"])[0] == key]

    # line up: one lag everywhere, or stop
    eo, ee = envelope(orig), envelope(enh)
    span0, span1 = used[0][1], used[-1][2]
    # check points inside the used islands: cut-away stretches (crew talk, retake gaps) can fool the envelope match
    def snap(c):
        a, b = min(((u[1], u[2]) for u in used), key=lambda u: 0 if u[0] <= c <= u[1] else min(abs(c - u[0]), abs(c - u[1])))
        if b - a >= 20:
            return min(max(c, a + 10), b - 10), 20.0
        return (a + b) / 2, max(4.0, b - a)
    checks = [snap(c) for c in np.linspace(span0 + 15, span1 - 15, 7)]
    centers = [c for c, _ in checks]
    lags = [lag_at(eo, ee, c, win=w) for c, w in checks]
    print("lag (ms) at", ", ".join(f"{mmss(c)}: {lg * 1000:+.0f}" for c, lg in zip(centers, lags)))
    if max(lags) - min(lags) > 0.003:
        raise SystemExit("the lag is not constant: the enhanced file drifts against the original")
    k = int(round(float(np.median(lags)) * SR))
    al = np.zeros_like(orig)
    src = enh[max(0, k):]
    dst0 = max(0, -k)
    m = min(len(src), len(orig) - dst0)
    al[dst0:dst0 + m] = src[:m]

    # same speech loudness over the used parts
    def cat(x):
        return np.concatenate([x[int(a * SR):int(b * SR)] for _, a, b in used])
    lo, le = loudness(cat(orig)), loudness(cat(al))
    gain = 10 ** ((lo - le) / 20)
    al *= gain
    peak = float(np.abs(al).max())
    lim = limit(al)
    held = (np.abs(lim - al) > 1e-3).sum() / SR
    print(f"loudness of the used parts: original {lo:.1f} LUFS, enhanced {le:.1f} LUFS -> gain {lo - le:+.1f} dB, "
          f"peak after gain {20 * np.log10(peak):.1f} dBFS, limiter held {held:.2f}s under -1 dBFS")
    if held > 30:   # a delayed copy differs almost everywhere
        raise SystemExit("the limiter moved the signal (delay not compensated)")
    al = lim

    # pauses inside the used parts, and speech the enhanced file lost
    do, de = frames_db(orig), frames_db(al)
    idx = np.concatenate([np.arange(int(a / FR), int(b / FR)) for _, a, b in used])
    idx = idx[idx < min(len(do), len(de))]
    po, pe = np.percentile(do[idx], 10), np.percentile(de[idx], 10)
    print(f"pauses (10th percentile of 50 ms frames): original {po:.1f} dB, enhanced {pe:.1f} dB ({pe - po:+.1f} dB)")
    speech = idx[do[idx] > po + 20]
    weak = speech[de[speech] < do[speech] - 15]
    spans = []
    for f in weak:
        if spans and f - spans[-1][1] <= 2:
            spans[-1][1] = f
        else:
            spans.append([f, f])
    spans = [s for s in spans if s[1] - s[0] >= 2]
    print(f"{len(spans)} places where enhanced speech is >15 dB weaker than the original (>=150 ms):")
    for f0, f1 in spans:
        t = f0 * FR
        isl = next(i for i, a, b in used if a <= t < b)
        print(f"  preview {mmss(isl['t0'] + t - (isl['src0'] - off))}  ({(f1 - f0 + 1) * FR:.2f}s, "
              f"original {do[f0:f1 + 1].max():.0f} dB, enhanced {de[f0:f1 + 1].max():.0f} dB)")

    out = os.path.join(W, "work", "audio48", key + "_enhanced.wav")
    clip = int((np.abs(al) > 1).sum())
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(al, -1, 1) * 32767).astype(np.int16).tobytes())
    print(f"wrote {out} (lag {k / SR * 1000:+.1f} ms, {clip} samples clipped)")


if __name__ == "__main__":
    main(os.path.expanduser(sys.argv[1]), sys.argv[2])
