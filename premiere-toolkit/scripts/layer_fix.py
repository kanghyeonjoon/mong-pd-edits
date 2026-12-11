"""Two captions never on screen at once (사용자 2026-11-01 on 11편 9:55.20: the answer's emphasis "다음 진료까지
기다리지 마세요" came in 15 frames before the question bar "병원에 꼭 말씀드려야 할 때는요?" went, while "언제일까요?" was
still being said: "이거 수정해줘"). From layer_audit.py's overlaps on the live timeline:
  - an emphasis starting under a question bar starts where the question bar ends (where the picture and the voice go
    to the answer), its whoosh with it;
  - a caption bar running a few frames into an emphasis ends where the emphasis starts (and an emphasis running into a
    bar ends where the bar starts).
The moves go through caption_retime.jsx, then snap_tags.jsx puts tags and whooshes back with their emphases.
Usage: layer_fix.py [--apply]
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_sync as fs  # noqa: E402
import layer_audit as la  # noqa: E402
import run_premiere as rp  # noqa: E402

STAMP = "자막겹침전_20261101"


def group(v, f, at_end):
    """A speaker unit's clips ending (or starting) at f, as caption_retime.jsx wants them."""
    k = 2 if at_end else 1
    out = []
    bars = [c for c in v[4] if c[k] == f and c[0].startswith("BAR_")]
    if not bars:
        return out
    gid = bars[0][0].rsplit("_", 1)[1]
    out.append([4, bars[0][0], False])
    for t, pre in ((5, "NAME_"), (6, "ROLE_")):
        if any(c[0] == pre + gid and c[k] == f for c in v[t]):
            out.append([t, pre + gid, False])
    line = [c for c in v[7] if c[k] == f]
    if line:
        out.append([7, line[0][0], False])
    return out


def plan(cen):
    v, edits = cen["v"], []
    found = la.audit(cen)
    for a, b in found["emphasis over a question bar"]:
        e = next((c for c in v[16] if c[1] == a), None)
        q = next((c for c in v[4] if c[0].startswith("QBAR") and c[2] == b), None)
        if e and q:   # the answer's emphasis came in early: it starts where the question bar ends
            sfx = [[c[0], c[1]] for t in (1, 2) for c in cen["a"][t] if c[1] == a]
            edits.append({"B": b, "xEnd": None, "yStart": a, "x": [], "y": [[16, e[0], True]], "sfx": sfx,
                          "why": f"{fs.tc(a)} {e[0]} starts under {q[0]}: {a}->{b}"})
        else:
            print("look: emphasis over a question bar", fs.tc(a), a, b)
    for a, b in found["emphasis over a caption bar"]:
        e_start = next((c for c in v[16] if c[1] == a), None)
        bar_end = next((c for c in v[4] if c[0].startswith("BAR_") and c[2] == b), None)
        e_end = next((c for c in v[16] if c[2] == b), None)
        bar_start = next((c for c in v[4] if c[0].startswith("BAR_") and c[1] == a), None)
        if e_start and bar_end and b - a <= 3:   # the bar runs into the emphasis: it ends where the emphasis starts
            x = group(v, b, True)
            edits.append({"B": a, "xEnd": b, "yStart": None, "x": x, "y": [], "sfx": [],
                          "why": f"{fs.tc(a)} {bar_end[0]} runs {b - a} f into {e_start[0]}: {b}->{a}"})
        elif e_end and bar_start and b - a <= 3:
            edits.append({"B": a, "xEnd": b, "yStart": None, "x": [[16, e_end[0], True]], "y": [], "sfx": [],
                          "why": f"{fs.tc(a)} {e_end[0]} runs {b - a} f into {bar_start[0]}: {b}->{a}"})
        else:
            print("look: emphasis over a caption bar", fs.tc(a), a, b)
    return edits


def main():
    base, cen, a1 = fs.read()
    edits = plan(cen)
    for e in edits:
        print(e["why"], "| x", [c[1] for c in e["x"]], "y", [c[1] for c in e["y"]], "sfx", e["sfx"])
    if "--apply" in sys.argv and edits:
        lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
        print(rp.call(lib + "\nvar D=" + json.dumps(base, ensure_ascii=False) + ";(function(){ guard(D); app.project.save(); return 'saved'; })();"))
        dst = os.path.join(os.path.dirname(base["proj"]), "백업", os.path.splitext(os.path.basename(base["proj"]))[0] + "_" + STAMP + ".prproj")
        if not os.path.exists(dst):
            shutil.copy2(base["proj"], dst)
            print("backup", dst)
        for step, d in (("caption_retime", dict(base, edits=edits)), ("snap_tags", dict(base, owners=fs.owners()))):
            body = open(os.path.join(rp.P, step + ".jsx"), encoding="utf-8").read()
            print(step, rp.call(lib + "\nvar D=" + json.dumps(d, ensure_ascii=False) + ";var LO=0,HI=0;\n(function(){\n" + body + "\n})();", 1200))


if __name__ == "__main__":
    main()
