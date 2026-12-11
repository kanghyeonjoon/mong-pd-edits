"""Print ASR words of master-time ranges compactly: wdump.py 74 120 [313 333 ...]"""
import json, os, sys
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ws = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
a = list(map(float, sys.argv[1:]))
for x, y in zip(a[::2], a[1::2]):
    print(f"=== {x}-{y}")
    line, prev = [], None
    for w in ws:
        if x <= w["T0"] < y:
            gap = "" if prev is None or w["T0"] - prev < 0.4 else f" <{w['T0'] - prev:.1f}s> "
            line.append(f"{gap}{w['T0']:.2f}{w['w']}")
            prev = w["T1"]
            if len(line) >= 10:
                print("  " + " ".join(line)); line = []
    if line:
        print("  " + " ".join(line))
