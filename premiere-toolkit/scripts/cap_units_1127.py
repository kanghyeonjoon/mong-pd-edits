"""Plan the emphasis edges (V17 against the name-bar group or a question around it) that fall on speech next to the pause
between the two lines, the same way cap_bounds_1127.py does dialogue lines (사용자 2026-11-27 "자막이 안맞아"). Read only;
writes premiere/data/caption_retime.json. x = every caption clip ending at the edge (bar V5, name V6, role V7, line V8,
Q V9, question V10, emphasis V17, tag V18), y = every one starting there; slide-in units (all but the line) are joined
first by caption_retime.jsx. Usage: asr-venv python cap_units_1127.py   (after live_audit_1127.py --dump)
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import live_audit_1127 as la
CAP = (4, 5, 6, 7, 8, 9, 16, 17)
ANIM = {4: True, 5: True, 6: True, 7: False, 8: True, 9: True, 16: True, 17: True}

def main():
    L = json.load(open(la.LIVE, encoding="utf-8"))
    db = la.voice_db(); sp, src, thr = la.speech_frames(L, db); n = L["end"]
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    lines = [l for l in plan["lines"] if l["k"] in ("L", "E", "Q", "X")]
    d5 = {r["name"]: r for r in json.load(open(os.path.join(W, "premiere", "data", "step05_captions.json"), encoding="utf-8"))["rows"]}
    a1 = sorted(L["a"][0], key=lambda c: c[1]); junc = set(c[1] for c in a1) | set(c[2] for c in a1)
    v = L["v"]
    def live(t):
        for c in a1:
            if c[3] - 1e-6 <= t <= c[4] + 1e-6: return c[1] + (t - c[3]) * 25
        return None
    def line_of(name):
        r = d5.get(name)
        if not r: return None
        f = r["f0"]; best = None
        for l in lines:
            if l["t0"] * 25 - 1.5 <= f <= l["t1"] * 25 + 1.5:
                if best is None or abs(l["t0"] * 25 - f) < abs(best["t0"] * 25 - f): best = l
        return best
    ends, starts = {}, {}
    for ti in CAP:
        for c in v[ti]:
            ends.setdefault(c[2], set()).add((ti, c[0])); starts.setdefault(c[1], set()).add((ti, c[0]))
    emph = {}
    for c in sorted(v[16], key=lambda c: c[1]):
        if c[0] not in emph: emph[c[0]] = [c[1], c[2]]
        else: emph[c[0]][1] = max(emph[c[0]][1], c[2])
    cuts = set(c[1] for c in v[0])
    edits, seen = [], set()
    for name, (s0, e1) in emph.items():
        for B in (s0, e1):
            if B in seen or B >= n: continue
            xs, ys = sorted(ends.get(B, set())), sorted(starts.get(B, set()))
            if not xs or not ys: continue
            xl = [o for o in xs if o[0] in (7, 9, 16)]; yl = [o for o in ys if o[0] in (7, 9, 16)]
            if not xl or not yl: continue
            la_, lb_ = line_of(xl[0][1]), line_of(yl[0][1])
            if not la_ or not lb_ or la_ is lb_: continue
            if la_.get("spk") != lb_.get("spk"): continue          # a speaker change goes with the picture cut
            xa, xb = live(la_["T1"]), live(lb_["T0"])
            if xa is None or xb is None: continue
            lo, hi = max(B - 8, 1), min(B + 9, n - 1); runs = []; f = lo
            while f < hi:
                if sp[f]: f += 1; continue
                g = f
                while g < hi and not sp[g]: g += 1
                runs.append((f, g)); f = g
            runs = [r for r in runs if r[1] - r[0] >= 2 or any(r[0] <= j <= r[1] for j in junc)]
            w0, w1 = min(xa, xb) - 3, max(xa, xb) + 3
            runs = [r for r in runs if min(r[1], w1) > max(r[0], w0) or r[0] <= w1 and r[1] >= w0]
            if not runs: continue
            p0, p1 = min(runs, key=lambda r: abs((r[0] + r[1]) / 2 - (w0 + w1) / 2))
            if p0 <= B <= p1 or min(abs(B - p0), abs(B - p1)) > 6: continue
            nb = max(p0, p1 - 2)
            if nb == B: continue
            seen.add(B)
            edits.append({"B": nb, "x": [[t, nm, ANIM[t]] for t, nm in xs], "xEnd": B, "y": [[t, nm, ANIM[t]] for t, nm in ys],
                          "yStart": B, "sfx": [], "why": f"{xl[0][1]}->{yl[0][1]} {la.tc(B)} {B}->{nb} pause {p0}-{p1}"})
    cfg = json.load(open(os.path.join(W, "premiere", "data", "census.json"), encoding="utf-8"))
    json.dump({"proj": cfg["proj"], "seq": cfg["seq"], "edits": edits},
              open(os.path.join(W, "premiere", "data", "caption_retime.json"), "w", encoding="utf-8"), ensure_ascii=False)
    for e in edits: print(" ", e["why"], "| x", [x[1] for x in e["x"]], "| y", [y[1] for y in e["y"]])
    print(len(edits), "emphasis edges to move")

if __name__ == "__main__":
    main()
