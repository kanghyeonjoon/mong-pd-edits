"""Plan caption changes that fall on speech next to the pause between two lines (사용자 2026-11-27 8:14 "자막이 안맞아":
"집에서 못 드시게…" came up 1.5 frames before "음식을" was over; the build put line changes on whisper's word times, which
run a few frames early or late at a sentence's first and last word). Read only; writes premiere/data/caption_retime.json
for premiere/caption_retime.jsx.

Only changes between two dialogue lines (V8) under one name bar (the same NAME clip spans both): a speaker change goes
with the picture cut (face_sync.py). For each change B between line A and line N (edit_plan lines, whisper T0/T1 placed
through the live A1 pieces), the pause between them is the run of quiet frames (voice under median-22 dB) nearest the
whisper boundary, within 6 frames of B. If B is not in that pause it moves to 2 frames before the next sound, but not
before the pause starts. Usage: asr-venv python cap_bounds_1127.py   (after live_audit_1127.py --dump)
"""
import bisect, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import live_audit_1127 as la

def main():
    L = json.load(open(la.LIVE, encoding="utf-8"))
    db = la.voice_db()
    sp, src, thr = la.speech_frames(L, db)
    n = L["end"]
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    lines = [l for l in plan["lines"] if l["k"] in ("L", "E", "Q", "X")]
    d5 = {r["name"]: r for r in json.load(open(os.path.join(W, "premiere", "data", "step05_captions.json"), encoding="utf-8"))["rows"]}
    a1 = sorted(L["a"][0], key=lambda c: c[1])
    def live(t):   # source seconds -> live frame, None if cut
        for c in a1:
            if c[3] - 1e-6 <= t <= c[4] + 1e-6: return c[1] + (t - c[3]) * 25
        return None
    def line_of(name):
        r = d5.get(name)
        if not r: return None
        f = r["f0"]
        best = None
        for l in lines:
            if l["t0"] * 25 - 1.5 <= f <= l["t1"] * 25 + 1.5:
                if best is None or abs(l["t0"] * 25 - f) < abs(best["t0"] * 25 - f): best = l
        return best
    names = sorted(L["v"][5], key=lambda c: c[1])   # V6 NAME
    def bar_at(f):
        for c in names:
            if c[1] <= f < c[2]: return c
        return None
    v8 = sorted(L["v"][7], key=lambda c: c[1])
    junc = set(c[1] for c in a1) | set(c[2] for c in a1)   # where the voice was cut
    def unit(i, step):   # the back-to-back pieces of the same name as v8[i], going back (-1) or on (+1)
        j = i
        while 0 <= j + step < len(v8) and v8[j + step][0] == v8[i][0] and (v8[j + step][1] == v8[j][2] if step > 0 else v8[j + step][2] == v8[j][1]):
            j += step
        return v8[j]
    edits, rep = [], []
    for i, (a, b) in enumerate(zip(v8, v8[1:])):
        if a[0] == b[0] or a[2] != b[1]: continue
        B = b[1]
        a_first, b_last = unit(i, -1), unit(i + 1, +1)
        na, nb = bar_at(B - 1), bar_at(B)
        if not na or not nb or na[0] != nb[0]: continue          # not one name bar over both lines
        la_, lb_ = line_of(a[0]), line_of(b[0])
        if not la_ or not lb_ or la_ is lb_: continue
        xa, xb = live(la_["T1"]), live(lb_["T0"])
        if xa is None or xb is None: continue
        lo, hi = max(B - 8, 1), min(B + 9, n - 1)
        runs = []
        f = lo
        while f < hi:
            if sp[f]: f += 1; continue
            g = f
            while g < hi and not sp[g]: g += 1
            runs.append((f, g)); f = g
        runs = [r for r in runs if r[1] - r[0] >= 2 or any(r[0] <= j <= r[1] for j in junc)]   # a real pause, or a cut
        if not runs: continue
        w0, w1 = min(xa, xb) - 3, max(xa, xb) + 3
        runs = [r for r in runs if min(r[1], w1) > max(r[0], w0) or r[0] <= w1 and r[1] >= w0]
        if not runs: continue
        def score(r):
            ov = min(r[1], w1) - max(r[0], w0)
            return (-(ov > 0), abs((r[0] + r[1]) / 2 - (w0 + w1) / 2))
        p0, p1 = min(runs, key=score)
        if p0 <= B <= p1: continue
        if min(abs(B - p0), abs(B - p1)) > 6: continue
        nb_ = max(p0, p1 - 2)
        if nb_ == B: continue
        if nb_ - a_first[1] < 8 or b_last[2] - nb_ < 8:
            rep.append(f"  skip {a[0]}->{b[0]} {B}->{nb_} (a line would get too short)"); continue
        edits.append({"B": nb_, "x": [[7, a[0], False]], "xEnd": B, "y": [[7, b[0], False]], "yStart": B, "sfx": [],
                      "why": f"{a[0]}->{b[0]} {la.tc(B)} {B}->{nb_} pause {p0}-{p1} whisper {xa:.0f}/{xb:.0f}"})
    cfg = json.load(open(os.path.join(W, "premiere", "data", "census.json"), encoding="utf-8"))
    json.dump({"proj": cfg["proj"], "seq": cfg["seq"], "edits": edits},
              open(os.path.join(W, "premiere", "data", "caption_retime.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for e in edits: print(" ", e["why"], f"({e['B'] - e['yStart']:+d})")
    print("\n".join(rep))
    print(len(edits), "line changes to move")

if __name__ == "__main__":
    main()
