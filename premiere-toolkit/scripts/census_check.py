"""Compare the timeline read back by census.jsx (work/census.json) with the step data, track by track.

Usage: census_check.py [step02_cameras.json]   (another camera data file, e.g. the one from before a change)
Run `run_premiere.py census` first. Prints each track that differs with up to three missing and extra clips
as (name, first frame, end frame); exits 1 when any track differs.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
DATA = os.path.join(W, "premiere", "data")


def load(step):
    return json.load(open(os.path.join(DATA, step + ".json"), encoding="utf-8"))


def expected(cams):
    exp = {}
    def add(g, t, name, f0, f1):
        exp.setdefault((g, t), set()).add((name, f0, f1))
    for r in cams["rows"] + load("step04_stills")["rows"]:
        add("v", r["tr"], r["name"], r["f0"], r["f0"] + r["n"])
    for r in load("step05_captions")["rows"]:
        add("v", r["vt"], r["name"], r["f0"], r["f1"])
    tr9 = load("step09_transitions")
    for r in tr9["rows"]:
        add("v", tr9["tr_flash"], f"FLASH_{r['cut']}", r["cut"] - 6, r["cut"] + 6)
    for r in load("step03_voice")["rows"]:   # voice on A1, camera mic on A5
        add("a", r.get("tr", 0), r["name"], r["f0"], r["f0"] + r["n"])
    au = load("step06_audio")
    for r in au["rows"]:
        add("a", r["tr"], r["name"], r["f0"], r["f0"] + r["n"])
    for m in au["music"]:
        add("a", au["bgm_tr"], m["name"], m["f0"], m["f0"] + m["n"])
    return exp


def main():
    cams = json.load(open(sys.argv[1], encoding="utf-8")) if len(sys.argv) > 1 else load("step02_cameras")
    census = json.load(open(os.path.join(W, "work", "census.json"), encoding="utf-8"))
    exp = expected(cams)
    bad = 0
    for g in ("v", "a"):
        for t, clips in enumerate(census[g]):
            have, want = set(map(tuple, clips)), exp.get((g, t), set())
            if have != want:
                bad += 1
                print(f"{g.upper()}{t + 1}: missing {sorted(want - have)[:3]} extra {sorted(have - want)[:3]}")
    print(f"tracks differing: {bad}; clips video {sum(map(len, census['v']))}, audio {sum(map(len, census['a']))}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
