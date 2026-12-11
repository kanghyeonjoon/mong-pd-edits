"""Who is speaking, from the two mics: A cam (원장A's mic) vs the 1S7A camera (원장B's camera).

Prints, per 0.1 s, the level difference 1S7A - A (dB) as a letter: F = 원장B louder on her
camera, M = 원장A, '.' = quiet. Calibrated on one stretch of each voice (CALIB, master time).
Usage: who.py T0 T1 [T0 T1 ...]
"""
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
A_SOURCES = cams.mic_sources()
CALIB = {"F": (25.2, 51.2), "M": (201.9, 218.9)}   # hook (원장B) and the first 병기 answer (원장A)


def load(name):
    with wave.open(os.path.join(W, "audio", name + "_16k.wav"), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


A = {k: load(k) for k, _, _ in A_SOURCES}
S = load(cams.CAMS["F"][0])


def db(x):
    n = len(x) // 1600
    return 20 * np.log10(np.sqrt((x[:n * 1600].reshape(n, 1600) ** 2).mean(1) + 1e-10))


def levels(T0, T1):
    key, off = next((k, o) for k, o, d in A_SOURCES if 0 <= T0 - o <= d)
    a = A[key][int((T0 - off) * SR):int((T1 - off) * SR)]
    s = S[int(T0 * SR):int(T1 * SR)]
    n = min(len(a), len(s))
    return db(a[:n]), db(s[:n])


def calib():
    fa, fs = levels(*CALIB["F"])
    ma, ms = levels(*CALIB["M"])
    loud_f = fa > np.percentile(fa, 60)
    loud_m = ma > np.percentile(ma, 60)
    return np.median((fs - fa)[loud_f]), np.median((ms - ma)[loud_m]), np.percentile(np.concatenate([fa, ma]), 15)


def main():
    df, dm, quiet = calib()
    mid = (df + dm) / 2
    print(f"calibration: F diff {df:.1f} dB, M diff {dm:.1f} dB, split {mid:.1f}, quiet below {quiet:.1f} dB (A mic)")
    args = [float(a) for a in sys.argv[1:]]
    for i in range(0, len(args), 2):
        T0, T1 = args[i], args[i + 1]
        a, s = levels(T0, T1)
        lab = "".join("." if max(x, y - (df - dm)) < quiet + 3 else ("F" if (y - x) > mid else "M") for x, y in zip(a, s))
        print(f"T {T0:7.2f} |{lab}|")


if __name__ == "__main__":
    main()
