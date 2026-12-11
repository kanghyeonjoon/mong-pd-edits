"""Words heard on the live timeline (listen_live.py) around given times, with the A1 voice seams (where the source
jumps) marked and each piece's source time (master T). Read only.

Usage: python3 seam_view.py m:ss[.ss] [m:ss ...]   (shows 6 s before to 6 s after each)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402

OFF = cams.FILES["A396"][1]


def sec(s):
    m, x = s.split(":")
    return int(m) * 60 + float(x)


def tc(s):
    return f"{int(s // 60)}:{s % 60:05.2f}"


def main():
    words = json.load(open(os.path.join(W, "work", "pause", "live_words.json"), encoding="utf-8"))
    a1 = json.load(open(os.path.join(W, "work", "a1_live.json"), encoding="utf-8"))
    for arg in sys.argv[1:]:
        t = sec(arg)
        lo, hi = t - 6, t + 6
        ev = []
        for name, f0, f1, ins in a1:
            if f1 / 25 > lo and f0 / 25 < hi:
                ev.append((f0 / 25, f"|| {name} {tc(f0 / 25)}-{tc(f1 / 25)} src T {ins + OFF:.2f}-{ins + OFF + (f1 - f0) / 25:.2f}"))
        for w in words:
            if lo <= w["start"] <= hi:
                ev.append((w["start"], f"   {tc(w['start'])}-{tc(w['end'])} {w['word'].strip()}{'?' if w['prob'] < 0.5 else ''}"))
        print(f"===== {arg}")
        for _, line in sorted(ev, key=lambda e: e[0]):
            print(line)


if __name__ == "__main__":
    main()
