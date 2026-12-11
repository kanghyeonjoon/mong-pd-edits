"""Read the live 12편 timeline without making its project the active one (the user may be working in another
project): census (work/census.json), every caption clip (work/caption_live.json) and the A1 voice clips
(work/a1_live.json). Same JSX as run_premiere.py census / caption_snapshot, with guard() swapped for one that finds
the sequence in the open project instead of switching Premiere to it.

Usage: ro_state.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402

RO_GUARD = """
function guard(D) {   // read only: the episode's sequence in its open project, which stays as it is (active or not)
    for (var i = 0; i < app.projects.numProjects; i++) {
        var p = app.projects[i];
        if (!same(p.path, D.proj)) continue;
        for (var j = 0; j < p.sequences.numSequences; j++) if (same(p.sequences[j].name, D.seq)) return p.sequences[j];
    }
    throw Error("not open: " + D.proj + " / " + D.seq);
}
"""
A1 = """var s = guard(D), o = []; function fr(t) { return Math.round(Number(t.ticks) / FT); }
var tr = s.audioTracks[0]; for (var i = 0; i < tr.clips.numItems; i++) { var c = tr.clips[i]; o.push([c.name, fr(c.start), fr(c.end), c.inPoint.seconds]); }
return JSON.stringify(o);"""


def ro_call(body, data, timeout=600):
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    return rp.call(lib + "\n" + RO_GUARD + "\nvar D=" + json.dumps(data, ensure_ascii=False) + ";var LO=0,HI=0;\n(function(){\n"
                   + body + "\n})();", timeout)


def main():
    cfg = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
    base = {"proj": cfg["proj"], "seq": cfg["seq"]}
    for step, out in (("census", "census.json"), ("caption_snapshot", "caption_live.json")):
        body = open(os.path.join(rp.P, step + ".jsx"), encoding="utf-8").read()
        print(step, ro_call(body, dict(base, out=os.path.join(W, "work", out))))
    a1 = ro_call(A1, base)
    json.dump(a1, open(os.path.join(W, "work", "a1_live.json"), "w"), ensure_ascii=False)
    print("a1", len(a1))


if __name__ == "__main__":
    main()
