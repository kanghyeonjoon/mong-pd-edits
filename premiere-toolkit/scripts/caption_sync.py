"""Line up every spoken caption of the live timeline with the speech under it (read only, for now).

User 2026-10-31 on 11편 (12편 the same, 2026-11-01): "이거 너무 빨리 나와 … 자막이 먼저 나오고 있어" (a question bar before the question), "이것도 자막
안 나와 이런 상황 없게 해줄래?" (an answer heard with no caption yet), "아직 말하는 중인데 자막이 바뀌어 이런 상황 없게
해줘" (the next caption while the last words are still being said).

Captions: dialogue (V8), emphasis (V17) and question text (V10), each joined from the pieces cuts left. Their words are
found by matching the caption text against the words heard (analysis/words.json placed through the live A1 pieces);
a question's words are everything between the captions around it, since the bar says it shorter. Where a caption's
speech starts and ends comes from the speech detector on the live voice (pause_plan.analyse) when there is a pause
there, else from the word boundary.
Reported per caption: how far it starts before its speech (lead, frames) and how long its last words go on after it
is gone (late), and stretches of speech with no caption at all.

Usage: asr-venv python caption_sync.py [--plan | --apply]
Writes work/caption_sync.json and prints the problems. --plan also writes the boundary moves (premiere/data/
caption_retime.json, work/caption_retime.txt); --apply saves, copies the project to 편집/백업 and runs caption_retime.jsx.

The moves. On screen the captions run as units, back to back: a speaker's caption group (bar V5, name V6, role V7, with
its dialogue lines V8), an emphasis (V17), a question (bar V5, Q V9, words V10 and the whoosh under its start). At each
place where one unit (or one dialogue line) gives way to the next, the change goes LEAD frames before the next speech
starts, but never before the last words of the one going are over (when the speech runs on, half way between). A move
larger than MAX frames is left for a look by hand (the words may be matched wrong). A question that comes in with a
camera spin (a flash on V3) keeps its start. A unit that runs a frame or two into a panel stops where the panel starts.
"""
import difflib
import hashlib
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import caption_polish as cpl  # noqa: E402
import pause_plan as pp  # noqa: E402

FPS = 25
TRACKS = {7: "dlg", 16: "emph", 9: "q"}


def norm(t):
    return re.sub(r"[\s.,!?·“”‘’\"'()~…-]", "", t)


def logical(caps):
    """Pieces of one caption (same track, name and text, back to back) joined."""
    out = []
    for c in sorted([c for c in caps if c["tr"] in TRACKS and c.get("t")], key=lambda c: (c["tr"], c["f0"])):
        last = out[-1] if out else None
        if last and last["tr"] == c["tr"] and last["name"] == c["name"] and last["t"] == c["t"] and c["f0"] - last["f1"] <= 1:
            last["f1"] = c["f1"]
            last["pieces"].append([c["f0"], c["f1"]])
        else:
            out.append({"tr": c["tr"], "kind": TRACKS[c["tr"]], "name": c["name"], "t": c["t"], "f0": c["f0"], "f1": c["f1"],
                        "pieces": [[c["f0"], c["f1"]]]})
    return sorted(out, key=lambda c: c["f0"])


def align(caps, words):
    """First and last word index of each caption (None when nothing matched)."""
    cs, cid = [], []
    for k, c in enumerate(caps):
        if c["kind"] == "q":
            continue
        t = norm(c["t"])
        cs.append(t)
        cid += [k] * len(t)
    ws, wid = [], []
    for k, w in enumerate(words):
        t = norm(w["word"])
        ws.append(t)
        wid += [k] * len(t)
    sm = difflib.SequenceMatcher(None, "".join(cs), "".join(ws), autojunk=False)
    hit = {}
    for a, b, n in sm.get_matching_blocks():
        for i in range(n):
            hit.setdefault(cid[a + i], []).append(wid[b + i])
    span = {}
    for k, c in enumerate(caps):
        h = hit.get(k)
        if h and len(h) >= max(2, 0.4 * len(norm(c["t"]))):
            span[k] = [min(h), max(h)]
    # a question: the words between the captions around it, from the longest pause after the caption before it to the
    # last word its shorter text still matches (the answer's first word, "첫째,", is not the question's)
    for k, c in enumerate(caps):
        if c["kind"] != "q":
            continue
        prev = max((span[j][1] for j in span if caps[j]["f0"] < c["f0"]), default=-1)
        nxt = min((span[j][0] for j in span if caps[j]["f0"] > c["f0"]), default=len(words))
        if nxt - prev <= 1:
            continue
        win = list(range(prev + 1, nxt))
        t, tid = "", []
        for i in win:
            n = norm(words[i]["word"])
            t += n
            tid += [i] * len(n)
        m = [tid[b + i] for a, b, n in difflib.SequenceMatcher(None, norm(c["t"]), t, autojunk=False).get_matching_blocks()
             for i in range(n) if n >= 2]
        first, last = (min(m), max(m)) if m else (win[0], win[-1])
        gaps = [(words[i]["start"] - words[i - 1]["end"], i) for i in range(prev + 2, first + 1)]
        start = max(gaps)[1] if gaps and max(gaps)[0] > 0.15 else prev + 1
        span[k] = [start, last]
    return span


LEAD = 2     # frames a caption comes before its speech
DIP = 18     # dB under the speech median that marks a closure between words in running speech
MAX = 25     # larger moves are left for a look by hand
# larger moves checked by hand against the words heard and let through (12편, 2026-11-01): the second half of the two-part
# emphasis "병기가 4기라는 뜻이지 / 말기라는 판정이 아닙니다" came in at "판정을"; it goes to "말기라는", 27 frames earlier
ALLOW = {"emph>emph 8381"}
BACKUP = "클라이언트12_4기말기_편집_자막시간전_20261101.prproj"


def units(caps, rows, live):
    """The units on screen in time order: speaker caption groups (with their dialogue lines), emphases, questions."""
    by = {}
    for c in caps:
        if c["tr"] in (4, 5, 6) and not c["name"].startswith("QBAR"):
            gid = c["name"].rsplit("_", 1)[1]
            g = by.setdefault(gid, {"kind": "group", "id": gid, "f0": c["f0"], "f1": c["f1"], "clips": set()})
            g["f0"], g["f1"] = min(g["f0"], c["f0"]), max(g["f1"], c["f1"])
            g["clips"].add((c["tr"], c["name"]))
    out = list(by.values())
    for g in out:
        g["clips"] = sorted(g["clips"])
        g["lines"] = [r for r in rows if r["kind"] == "dlg" and g["f0"] <= (r["f0"] + r["f1"]) / 2 < g["f1"]]
        ok = [r for r in g["lines"] if r.get("words")]
        g["on"] = g["lines"][0].get("on") if g["lines"] else None
        g["off"] = g["lines"][-1].get("off") if g["lines"] else None
        if not ok:
            g["on"] = g["off"] = None
    for r in rows:
        if r["kind"] == "emph":
            out.append({**r, "clips": [(16, r["name"])]})
        elif r["kind"] == "q":
            qid = r["name"].split("_", 1)[1]
            out.append({**r, "clips": [(4, "QBAR_" + qid), (8, "Q_" + qid), (9, r["name"])],
                        "spin": any(abs(f0 + 6 - r["f0"]) <= 3 for _, f0, f1 in live["flash"])})
    return sorted(out, key=lambda u: u["f0"])


SOUND = {}   # the live voice's level (10 ms) and speech median, set in main()


def meet(xoff, yon):
    """Where one caption gives way to the next (frame): LEAD frames before the end of the longest pause between them,
    else the quietest frame near the next first word (a stop's closure before it)."""
    if xoff is None or yon is None:
        return None
    db, thr = SOUND["db"], SOUND["med"] - pp.BREATH
    lo, hi = int(min(xoff, yon)) - 10, int(max(xoff, yon)) + 10
    f10 = [db[f * 4:f * 4 + 4].mean() for f in range(lo, hi)]   # per video frame
    quiet = [v < thr for v in f10]
    runs, k = [], 0
    while k < len(quiet):
        if quiet[k]:
            j = k
            while j < len(quiet) and quiet[j]:
                j += 1
            if j - k >= 2 and lo + j >= xoff - 2:   # a pause of at least two frames after the last words
                runs.append((lo + k, lo + j))
            k = j
        else:
            k += 1
    runs = [r for r in runs if r[0] <= yon + 2]
    if runs:   # the longest pause between them (words between belong to the side the pause leaves them on)
        a, b = max(runs, key=lambda r: (r[1] - r[0], r[0]))
        return max(a + 1, b - LEAD)
    # running speech: the clear dip (a stop's closure, DIP dB under the speech) nearest the next word's first sound
    win = range(round(yon) - 6, round(yon) + 8)
    deep = [f for f in win if db[f * 4:f * 4 + 4].min() <= SOUND["med"] - DIP]
    if not deep:
        return round(yon) - LEAD
    groups = []
    for f in deep:
        if groups and f == groups[-1][-1] + 1:
            groups[-1].append(f)
        else:
            groups.append([f])
    g = min(groups, key=lambda g: abs((g[0] + g[-1]) / 2 - yon))
    return max(g[0] + 1, g[-1] + 1 - LEAD)


def plan_edits(cl, caps, live):
    us = units(caps, cl, live)
    panels = {}
    for name, f0, f1, ins in live["panels"]:
        if name not in panels or ins < panels[name][1]:
            panels[name] = (f0, ins)
    pstart = sorted(f0 for f0, _ in panels.values())
    edits, notes = [], []

    def anim(u):
        return u["kind"] in ("emph", "q")

    def side(u, at_end):
        return [[t, n, anim(u)] for t, n in u["clips"]] + (
            [[7, (u["lines"][-1] if at_end else u["lines"][0])["name"], False]] if u["kind"] == "group" and u["lines"] else [])

    def add(x, y, xend, ystart, b, why, any_size=False):
        cur = ystart if y else xend
        if b is None or b == cur or not any_size and abs(b - cur) < 2 and (not x or abs(b - xend) < 2):
            return
        if abs(b - cur) > MAX and why not in ALLOW:
            notes.append(f"{why}: {cur}->{b} is {b - cur:+d} f, left for a look")
            return
        e = {"B": b, "xEnd": xend, "yStart": ystart, "x": x, "y": y, "why": why, "sfx": []}
        if y and any(c[0] == 9 for c in y) and b != ystart:   # the question's whoosh goes with it
            e["sfx"] = [[n, f0] for n, f0, f1 in live["sfx"] if abs(f0 - ystart) <= 3]
        edits.append(e)

    for x, y in zip(us, us[1:]):
        gap = y["f0"] - x["f1"]
        if 0 <= gap <= 10:
            if y.get("spin"):
                continue
            add(side(x, True), side(y, False), x["f1"], y["f0"], meet(x.get("off"), y.get("on")),
                f"{x['kind']}>{y['kind']} {x['f1']}")
    for p_, u, n_ in zip([None] + us[:-1], us, us[1:] + [None]):   # a unit with nothing right before or after it
        if u.get("off") is not None and (n_ is None or n_["f0"] - u["f1"] > 10) and u["off"] - u["f1"] > 2:
            add(side(u, True), [], u["f1"], None, round(min(u["off"] + LEAD, (n_["f0"] - 1) if n_ else 9e9)), f"end {u['f1']}")
        if u.get("on") is not None and (p_ is None or u["f0"] - p_["f1"] > 10) and u["f0"] - u["on"] > 2 and not u.get("spin"):
            add([], side(u, False), None, u["f0"], round(max(u["on"] - LEAD, (p_["f1"] + 1) if p_ else 0)), f"start {u['f0']}")
    for u in us:   # dialogue lines inside a group
        if u["kind"] != "group":
            continue
        for a, b in zip(u["lines"], u["lines"][1:]):
            if b["f0"] - a["f1"] == 0 and a.get("words") and b.get("words"):
                add([[7, a["name"], False]], [[7, b["name"], False]], a["f1"], b["f0"], meet(a["off"], b["on"]), f"line {a['f1']}")
    for u in us:   # a unit that runs a frame or two into a panel stops there
        p = next((p for p in pstart if u["f0"] < p < u["f1"] and u["f1"] - p <= 3), None)
        if p is not None:
            add(side(u, True), [], u["f1"], None, p, f"panel {p}", any_size=True)
    return us, edits, notes


def main():
    cfg, caps, a1 = cpl.live_state()
    live = pp.read_live()
    words = pp.analyse(live)
    vad = json.load(open(os.path.join(pp.OUT, "vad.json")))
    sig = hashlib.md5(json.dumps(live["a1"]).encode()).hexdigest()
    lw = os.path.join(pp.OUT, "live_words.json")
    if os.path.exists(lw) and os.path.exists(lw + ".sig") and open(lw + ".sig").read() == sig:
        words = [{"start": w["start"], "end": w["end"], "word": w["word"].strip()} for w in json.load(open(lw, encoding="utf-8"))]
        print("words: re-transcribed from the live voice")
    ed = pp.ae.Edit(pp.OUT, {"pause": "tight"})
    sp = ed.speech(0.0, len(ed.x) / pp.SR)
    SOUND.update(db=ed.db, med=float(np.median(np.concatenate([ed.db[int(a * 100):int(b * 100)] for a, b in sp]))))
    cl = logical(caps)
    span = align(cl, words)

    def vad_at(t):
        return next(((s, e) for s, e in vad if s - 0.02 <= t <= e + 0.02), None)

    rows = []
    for k, c in enumerate(cl):
        if k not in span:
            rows.append({**c, "words": None})
            continue
        w0, w1 = words[span[k][0]], words[span[k][1]]
        on, off = w0["start"], w1["end"]
        # the speech edge: the detector's segment start/end when it lies within the caption's own words
        v = next(((s, e) for s, e in vad if e > on and s < w0["end"]), None)
        if v and v[0] > on - 1.0:
            prev_end = words[span[k][0] - 1]["end"] if span[k][0] > 0 else -9
            if v[0] >= prev_end - 0.05:
                on = v[0]
        v = next(((s, e) for s, e in reversed(vad) if s < off and e > w1["start"]), None)
        if v and v[1] < off + 1.0:
            next_start = words[span[k][1] + 1]["start"] if span[k][1] + 1 < len(words) else 9e9
            if v[1] <= next_start + 0.05:
                off = v[1]
        rows.append({**c, "words": span[k], "heard": " ".join(w["word"] for w in words[span[k][0]:span[k][1] + 1]),
                     "on": round(on * FPS, 1), "off": round(off * FPS, 1),
                     "lead": round(on * FPS - c["f0"], 1), "late": round(off * FPS - c["f1"], 1)})
    json.dump(rows, open(os.path.join(W, "work", "caption_sync.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    tc = lambda f: f"{int(f / FPS // 60)}:{f / FPS % 60:05.2f}"
    early = [r for r in rows if r.get("words") and r["lead"] > 6]
    late_start = [r for r in rows if r.get("words") and r["lead"] < -3]
    cut_off = [r for r in rows if r.get("words") and r["late"] > 3]
    print(f"{len(rows)} captions, {sum(1 for r in rows if not r.get('words'))} unmatched")
    print(f"appear > 0.24 s before their speech: {len(early)}")
    for r in early[:12]:
        print(f"  {tc(r['f0'])} {r['kind']} lead {r['lead']:.0f}f | {r['t']} || {r['heard'][:40]}")
    print(f"speech starts before its caption (> 3 f): {len(late_start)}")
    for r in late_start[:12]:
        print(f"  {tc(r['f0'])} {r['kind']} {-r['lead']:.0f}f late | {r['t']} || {r['heard'][:40]}")
    print(f"last words still heard after the caption is gone (> 3 f): {len(cut_off)}")
    for r in cut_off[:12]:
        print(f"  {tc(r['f1'])} {r['kind']} {r['late']:.0f}f | {r['t']} || {r['heard'][-40:]}")
    if "--plan" not in sys.argv and "--apply" not in sys.argv:
        return
    us, edits, notes = plan_edits(rows, caps, live)
    data = {**pp.cfg(), "edits": edits}
    json.dump(data, open(os.path.join(pp.rp.P, "data", "caption_retime.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log = [f"{tc(e['yStart'] if e['y'] else e['xEnd'])} {e['why']:22s} -> {tc(e['B'])} ({e['B'] - (e['yStart'] if e['y'] else e['xEnd']):+d} f)"
           for e in edits] + notes
    open(os.path.join(W, "work", "caption_retime.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
    print(f"{len(edits)} moves ({sum(1 for e in edits if e['why'].startswith('line'))} between lines), {len(notes)} left for a look")
    if "--apply" in sys.argv:
        print(pp.rp.call('app.project.save(); "saved"'))
        dst = os.path.join(os.path.dirname(data["proj"]), "백업", BACKUP)
        if not os.path.exists(dst):
            import shutil
            shutil.copy2(data["proj"], dst)
            print("backup", dst)
        print(pp.run("caption_retime", data, 1800))


if __name__ == "__main__":
    main()
