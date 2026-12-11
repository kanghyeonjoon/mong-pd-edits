"""Line up every dialogue caption (V8) of the live timeline with the words under it (read only).

Usage: caption_review.py [out.tsv]
Needs work/caption_live.json (run_premiere.py caption_snapshot) and work/a1_live.json (live A1 clips with in points).
Words (analysis/words.json, master time T) are placed on the timeline through the live A1 voice clips, so hand cuts
are followed. Per caption: frames, speaker, length, characters per second, how far the caption leads the first word
and outlasts the last one (frames), and the words heard under it. A boundary that falls inside a word is marked.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402

OFF = cams.FILES["A396"][1]


def load(p):
    return json.load(open(os.path.join(W, p), encoding="utf-8"))


def words_on_timeline():
    a1 = load("work/a1_live.json")
    out = []
    for w in load("analysis/words.json"):
        s0, s1 = w["T0"] - OFF, w["T1"] - OFF
        for name, a, b, i in a1:
            e = i + (b - a) / 25
            if s0 < e and s1 > i:   # the word is (partly) in this clip
                t0 = a + (max(s0, i) - i) * 25
                t1 = a + (min(s1, e) - i) * 25
                out.append({"w": w["w"].strip(), "f0": t0, "f1": t1, "cut": s0 < i or s1 > e, "spk": w.get("spk")})
    out.sort(key=lambda x: x["f0"])
    return out


def main():
    caps = load("work/caption_live.json")
    dlg = sorted([c for c in caps if c["tr"] == 7], key=lambda c: c["f0"])
    names = sorted([c for c in caps if c["tr"] == 5], key=lambda c: c["f0"])
    words = words_on_timeline()
    rows = []
    for k, c in enumerate(dlg):
        spk = next((n["t"] for n in names if n["f0"] <= c["f0"] < n["f1"]), "?")
        ws = [w for w in words if c["f0"] <= (w["f0"] + w["f1"]) / 2 < c["f1"]]
        heard = " ".join(w["w"] for w in ws)
        lead = round(ws[0]["f0"] - c["f0"], 1) if ws else None
        tail = round(c["f1"] - ws[-1]["f1"], 1) if ws else None
        inside = [w["w"] for w in words if w["f0"] + 1 < c["f1"] < w["f1"] - 1]
        txt = c["t"]
        n = len(txt.replace(" ", ""))
        dur = (c["f1"] - c["f0"]) / 25
        rows.append({"i": k, "name": c["name"], "f0": c["f0"], "f1": c["f1"], "spk": spk, "t": txt, "n": n, "dur": dur,
                     "cps": round(n / dur, 1) if dur else 0, "lead": lead, "tail": tail, "midword": inside, "heard": heard})
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(W, "work", "caption_review.json")
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    for r in rows:
        tc = f"{int(r['f0'] / 25 // 60)}:{r['f0'] / 25 % 60:05.2f}"
        flag = ("MID " if r["midword"] else "") + ("LONG " if r["n"] > 22 else "") + ("SHORT " if r["dur"] < 1.0 else "")
        print(f"{r['i']:3d} {tc} {r['spk'][:2]} n{r['n']:2d} {r['dur']:4.1f}s lead{r['lead']} tail{r['tail']} {flag}| {r['t']}  || {r['heard']}")


if __name__ == "__main__":
    main()
