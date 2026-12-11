"""words_at.py T0 T1 [T0 T1 ...]: the ASR words (analysis/words.json) in master-time windows, with speaker and gaps."""
import json, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
words = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
a = [float(v) for v in sys.argv[1:]]
for t0, t1 in zip(a[::2], a[1::2]):
    print(f"=== {t0:.2f}-{t1:.2f}")
    prev = None
    line = []
    for r in words:
        if r["T1"] < t0 or r["T0"] > t1:
            continue
        if prev is not None and r["T0"] - prev > 0.6:
            line.append(f"| {r['T0'] - prev:.1f}s |")
        line.append(f"{r['T0']:.2f}{r['spk']}:{r['w'].strip()}")
        prev = r["T1"]
    print("  " + " ".join(line))
