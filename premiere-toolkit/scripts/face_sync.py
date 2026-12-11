"""The speaker's caption and the face on screen change together (사용자 2026-11-01 on 11편: 3:43.80 원장B's bar
"두 번째는요?" still up over 원장A with the tag "오늘 밤부터 ②" ahead of its emphasis, "이런거 없게좀 해줘"; and 원장A's
caption already up over 원장B, "화면 전환이 안되었는데 자막이 이미 바뀌어잇어"). caption_sync.py had put the caption
changes 2 frames before the next speaker's first sound and left the camera cuts, tags and whooshes where they were.

Where a name bar (or a question bar, 원장B's) is up over the other person's face (the one-shot on V1, or the speaker
window of a panel on V2) for a few frames at a change of speaker, the caption change moves to the picture change
(caption_retime.jsx) when nobody speaks between the two, or when the picture changes where A1 joins one speaker's
voice clip to the other's: the build cut the voice there, so that is where the speaker changes (5:03.76 "않나요?" was
still being said under 원장A's caption; 6:22.60 원장A's "그건" under 원장B's). Other cases are only listed.
Then every tag (V18) runs exactly with its emphasis (V17) and every emphasis or question whoosh starts with it
(snap_tags.jsx). Speech is the voice file's (voice_speech.py) read through A1 as it is now.

Usage: face_sync.py [--apply]
Without --apply it prints the plan (premiere/data/face_sync.json). --apply saves, copies the project to 편집/백업 and
runs the three steps; each one checks its clips first and leaves a change out if a clip is not where the plan saw it.
"""
import bisect
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ro_state  # noqa: E402
import run_premiere as rp  # noqa: E402

STAMP = "화면자막맞추기전_20261203"
DATA = os.path.join(rp.P, "data", "face_sync.json")
CAPS = (4, 5, 6, 7, 8, 9, 16)   # V5 bars, V6 name, V7 role, V8 lines, V9 Q, V10 question, V17 emphasis
A1Q = """var s = guard(D), o = []; function fr(t) { return Math.round(Number(t.ticks) / FT); }
var tr = s.audioTracks[0]; for (var i = 0; i < tr.clips.numItems; i++) { var c = tr.clips[i]; o.push([c.name, fr(c.start), fr(c.end), c.inPoint.seconds]); }
return JSON.stringify(o);"""


def tc(f):
    return f"{f // 1500}:{f % 1500 / 25:05.2f}"


def read():
    cfg = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
    base = {"proj": cfg["proj"], "seq": cfg["seq"]}
    body = open(os.path.join(rp.P, "census.jsx"), encoding="utf-8").read()
    ro_state.ro_call(body, dict(base, out=os.path.join(W, "work", "census.json")))
    cen = json.load(open(os.path.join(W, "work", "census.json"), encoding="utf-8"))
    return base, cen, ro_state.ro_call(A1Q, base)


def speech_fn(a1):
    vs = json.load(open(os.path.join(W, "work", "voice_speech.json"), encoding="utf-8"))
    if not vs.get("T"):
        raise SystemExit("work/voice_speech.json is not in master T: run voice_speech.py again (17편, two mic files)")
    sp = vs["speech"]
    import live_audit_1127 as la
    off = la.voice_off()   # 17편: A1 in points + the mic file's offset = master T, the time of voice_speech.json
    starts = [a for a, b in sp]
    a1 = sorted(a1, key=lambda c: c[1])
    a1s = [c[1] for c in a1]

    def at(f):   # is the voice heard during timeline frame f
        k = bisect.bisect_right(a1s, f) - 1
        if k < 0 or f >= a1[k][2]:
            return False
        t0 = a1[k][3] + off[a1[k][0]] + (f - a1[k][1]) / 25
        j = bisect.bisect_right(starts, t0 + 0.04) - 1
        return j >= 0 and sp[j][1] > t0
    return at


def paint(n, clips, val):
    arr = [None] * n
    for c in clips:
        v = val(c)
        if v is None:
            continue
        for x in range(max(0, c[1]), min(n, c[2])):
            arr[x] = v
    return arr


def plan(cen, a1):
    v = cen["v"]
    n = max(c[2] for t in v for c in t)
    cam = paint(n, v[0], lambda c: "F" if c[0].startswith("CAM_F") else "M" if c[0].startswith("CAM_M") else None)
    wide = paint(n, [c for c in v[1] if c[0].startswith("CAM_WIDE")], lambda c: 1)
    pip = paint(n, [c for c in v[1] if c[0].startswith("CAM_PIP")], lambda c: "F" if "_F_" in c[0] else "M")
    panel = paint(n, v[3], lambda c: 1)
    cover = paint(n, v[2], lambda c: 1)
    face = [None if cover[x] else (pip[x] if panel[x] else None if wide[x] else cam[x]) for x in range(n)]
    who = paint(n, v[4], lambda c: "F" if c[0].startswith(("BAR_F", "QBAR")) else "M" if c[0].startswith("BAR_M") else None)
    speech = speech_fn(a1)
    joins = {c[1] for c in a1} & {c[2] for c in a1}
    ends = {}
    starts = {}
    for t in CAPS:
        for c in v[t]:
            ends.setdefault(c[2], []).append((t, c))
            starts.setdefault(c[1], []).append((t, c))

    def unit(f, at_end):   # the caption unit ending (or starting) at f, as caption_retime.jsx wants it
        side = ends if at_end else starts
        out, seen = [], set()
        for t, c in side.get(f, []):
            name = c[0]
            if t == 4 and name.startswith("QBAR") or t in (8, 9):
                qid = name.split("_", 1)[1]
                for tt, nm in ((4, "QBAR_" + qid), (8, "Q_" + qid), (9, "QTXT_" + qid)):
                    seen.add((tt, nm, True))
            elif t in (4, 5, 6):
                gid = name.rsplit("_", 1)[1]
                for tt, pre in ((4, name if t == 4 else None), (5, "NAME_" + gid), (6, "ROLE_" + gid)):
                    if pre:
                        seen.add((tt, pre, False))
            elif t == 16:
                seen.add((16, name, True))
        names = {(t, c[0]) for t, c in side.get(f, [])}
        for t, nm, an in sorted(seen):
            if (t, nm) in names:
                out.append([t, nm, an])
        if any(t in (4, 5, 6) and not c[0].startswith("QBAR") for t, c in side.get(f, [])):
            line = [c for t, c in side.get(f, []) if t == 7]
            if line:
                out.append([7, line[0][0], False])
        return out

    edits, look = [], []
    x = 0
    while x < n:
        bad = who[x] and face[x] and who[x] != face[x]
        if not bad:
            x += 1
            continue
        w0 = x
        while x < n and who[x] and face[x] and who[x] != face[x] and who[x] == who[w0] and face[x] == face[w0]:
            x += 1
        w1 = x
        cap0, cap1 = who[w0 - 1] != who[w0], w1 < n and who[w1] != who[w1 - 1]
        cut0, cut1 = face[w0 - 1] != face[w0], w1 < n and face[w1] != face[w1 - 1]
        talk = [f for f in range(w0, w1) if speech(f)]
        what = f"{tc(w0)} {w0}-{w1} ({w1 - w0} f) {who[w0]} bar over {face[w0]}"
        if cap0 and cut1 and not cut0:
            b, c = w0, w1
        elif cut0 and cap1 and not cap0:
            c, b = w0, w1
        else:
            look.append(what + ": caption and picture do not change at its two ends")
            continue
        join = any(abs(j - c) <= 1 for j in joins)
        if talk and not join:
            look.append(what + f": speech {len(talk)} f between the caption change {b} and the cut {c}, no voice join at the cut")
            continue
        X, Y = unit(b, True), unit(b, False)
        if not X and not Y:
            look.append(what + ": no caption unit changes at " + str(b))
            continue
        edits.append({"B": c, "xEnd": b, "yStart": b, "x": X, "y": Y, "sfx": [],
                      "why": what + f": caption {b}->{c} ({'voice join' if talk else 'pause'})"})
    return edits, look


def main():
    base, cen, a1 = read()
    edits, look = plan(cen, a1)
    for e in edits:
        print("caption", e["why"], "| x", [c[1] for c in e["x"]], "y", [c[1] for c in e["y"]])
    for s in look:
        print("look", s)
    data = dict(base, edits=edits)
    json.dump(data, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if "--apply" in sys.argv:
        lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
        print(rp.call(lib + "\nvar D=" + json.dumps(base, ensure_ascii=False) + ";(function(){ guard(D); app.project.save(); return 'saved'; })();"))
        dst = os.path.join(os.path.dirname(base["proj"]), "백업", os.path.splitext(os.path.basename(base["proj"]))[0] + "_" + STAMP + ".prproj")
        if not os.path.exists(dst):
            shutil.copy2(base["proj"], dst)
            print("backup", dst)
        for step in ("caption_retime", "snap_tags"):
            body = open(os.path.join(rp.P, step + ".jsx"), encoding="utf-8").read()
            d = data if step != "snap_tags" else dict(base, owners=owners())
            print(step, rp.call(lib + "\nvar D=" + json.dumps(d, ensure_ascii=False) + ";var LO=0,HI=0;\n(function(){\n" + body + "\n})();", 1200))


def owners():
    """SFX clip name -> [track, clip name of the emphasis or question bar it starts with, length in frames] (the build
    placed each at its owner's first frame, and the clips are named by that frame)."""
    rows = json.load(open(os.path.join(rp.P, "data", "step06_audio.json"), encoding="utf-8"))["rows"]
    lines = json.load(open(os.path.join(rp.P, "data", "step05_captions.json"), encoding="utf-8"))["rows"]
    have = {r["name"] for r in lines} | {r["name"] for r in json.load(open(os.path.join(rp.P, "data", "step04_stills.json"), encoding="utf-8"))["rows"]}
    out = {}
    for r in rows:
        for pre, tr in (("EMPH_", 16), ("QBAR_", 4)):
            if f"{pre}{r['f0']}" in have:
                out[r["name"]] = [tr, f"{pre}{r['f0']}", r["n"]]
    return out


if __name__ == "__main__":
    main()
