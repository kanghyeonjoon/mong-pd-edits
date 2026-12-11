"""Find the time offset between two 16 kHz mono WAVs.

Reports d such that ref_time = other_time + d, from a coarse onset-envelope
cross-correlation refined on raw audio at several windows (to expose drift).

Usage: sync.py ref.wav other.wav [other2.wav ...]
"""
import json
import sys
import wave

import numpy as np

SR = 16000
HOP = 160  # 10 ms


def load(path):
    with wave.open(path, "rb") as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0


def envelope(x):
    n = len(x) // HOP
    frames = x[: n * HOP].reshape(n, HOP)
    e = np.log(np.sqrt((frames ** 2).mean(axis=1)) + 1e-4)
    d = np.diff(e, prepend=e[0])
    d = np.clip(d, 0, None)
    d -= d.mean()
    return d / (d.std() + 1e-9)


def xcorr(a, b):
    """corr[k] = sum_t a[t + k] * b[t] for k in (-(len(b)-1), len(a)-1)."""
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    c = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    pos = c[: len(a)]
    neg = c[n - (len(b) - 1):] if len(b) > 1 else np.array([])
    full = np.concatenate([neg, pos])
    lags = np.arange(-(len(b) - 1), len(a))
    return lags, full


def bandpass(x):
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    spec[(f < 250) | (f > 3500)] = 0
    return np.fft.irfft(spec, len(x))


def refine(ref, oth, d, t0, win=12.0, search=0.08):
    a0 = int((t0 + d - search) * SR)
    b0 = int(t0 * SR)
    b = oth[b0: b0 + int(win * SR)]
    a = ref[a0: a0 + int((win + 2 * search) * SR)]
    if len(b) < win * SR * 0.9 or len(a) < len(b) or a0 < 0:
        return None
    a, b = bandpass(a), bandpass(b)
    lags, c = xcorr(a, b)
    keep = (lags >= 0) & (lags <= int(2 * search * SR))
    lags, c = lags[keep], c[keep]
    k = int(np.argmax(c))
    norm = np.sqrt((b ** 2).sum() * (a[lags[k]: lags[k] + len(b)] ** 2).sum()) + 1e-9
    return {"t_other": round(t0, 2), "d": round(d - search + lags[k] / SR, 4),
            "ncc": round(float(c[k] / norm), 3)}


def main():
    ref_path = sys.argv[1]
    ref = load(ref_path)
    er = envelope(ref)
    out = {"ref": ref_path, "ref_dur": round(len(ref) / SR, 3), "pairs": []}
    for p in sys.argv[2:]:
        oth = load(p)
        eo = envelope(oth)
        lags, c = xcorr(er, eo)
        k = int(np.argmax(c))
        d = lags[k] * HOP / SR
        mask = np.abs(lags - lags[k]) > 200
        ratio = float(c[k] / (np.max(c[mask]) + 1e-9))
        ov0 = max(0.0, -d)
        ov1 = min(len(oth) / SR, len(ref) / SR - d)
        windows = []
        if ov1 - ov0 > 30:
            for t0 in np.linspace(ov0 + 5, ov1 - 20, 7):
                r = refine(ref, oth, d, float(t0))
                if r:
                    windows.append(r)
        out["pairs"].append({"other": p, "other_dur": round(len(oth) / SR, 3),
                             "coarse_d": round(d, 3), "peak_ratio": round(ratio, 2),
                             "overlap_other": [round(ov0, 2), round(ov1, 2)],
                             "refined": windows})
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
