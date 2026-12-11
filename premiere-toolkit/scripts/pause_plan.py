"""Tighten the pauses of the live timeline the 레퍼런스 채널 way (user 2026-10-31 on 11편: "공백이 너무 긴데 이런구간들 없게
만들어줄래? 레퍼런스 채널은 잘 편집되었는데 클라이언트 병원은 텀이 너무 길어"; 2026-11-01 "12편도 같은작업해줘").

The rule is 레퍼런스 채널's 'tight' pause cut (capcut-auto-edit auto_edit.py, from the 상부장 Mac work of 2026-10-21): a pause
of more than 0.30 s between stretches of speech is cut down to about 0.2 s (0.12 s after the sound ends, 0.08 s before
the next first sound); voiced, loud and recognised-word frames are never cut, and no cut is shorter than 0.2 s. It runs
on the voice as the live timeline plays it (the A1 pieces of the Adobe Podcast voice put at their timeline places) with
Silero speech detection and the words of analysis/words.json placed through the A1 pieces. The in-breath before a
phrase is cut as well (tight_cuts): auto_edit keeps it, and in this quiet voice it left 0.3~0.5 s in most pauses.
On top of it:
  - where the speaker changes, TURN s of pause stay
  - where fix_cuts.py took words out, REMOVED s stay (레퍼런스 채널: 0.4~0.5 s where words were cut)
  - the first OPEN s and everything after the last word + END_PAD s stay
  - nothing is cut inside an effect sound, a question flash, or the first ANIM frames of a caption or bar that slides in
The plan is kept in source terms (seconds of the voice file, per A1 piece), so pause_apply.jsx can map each cut onto
the timeline again right before taking it out (Extract on every track, latest first) and skip a cut that changed.

Usage: asr-venv python pause_plan.py [--apply]
Writes premiere/data/pause_apply.json and work/pause/plan.txt (every cut with the words around it).
--apply saves the project, copies it to 편집/백업, then runs pause_apply.jsx.
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402
import ro_state  # noqa: E402
import run_premiere as rp  # noqa: E402

TOOL = os.path.expanduser("~/클로드코드/컴포넌트/thecomponent-scripts/editing-history/thecomponent-20261023-capcut/tools/capcut-auto-edit")
sys.path.insert(0, TOOL)
import auto_edit as ae  # noqa: E402

FPS = 25
TURN = 0.30
REMOVED = 0.45
OPEN = 1.0
END_PAD = 1.5
ANIM = 9
BREATH = 22        # dB under the speech median where a sound edge is (auto_edit: room + 6 dB)
VOICED = 25        # dB under the speech median above which a voiced frame is kept (auto_edit: room + 10 dB)
SR = ae.RATE
OUT = os.path.join(W, "work", "pause")
DATA = os.path.join(rp.P, "data", "pause_apply.json")
BACKUP = "클라이언트12_4기말기_편집_쉼줄이기전_20261101.prproj"
OFF = cams.FILES[cams.MIC[0]][1]
# source stretches (master time T) fix_cuts.py took out of 12편 (filled in once they are out)
FIXED = []


def cfg():
    c = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
    return {"proj": c["proj"], "seq": c["seq"]}


def run(step, data, timeout=600):
    path = os.path.join(rp.P, "data", step + ".json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, step + ".jsx"), encoding="utf-8").read()
    return rp.call(lib + "\n" + f'var D=loadJSON("{path}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();", timeout)


def live_voice(live):
    """The A1 voice as the timeline plays it (16 kHz mono) and the words placed on it (timeline seconds).
    17편: A1 pieces come from two Adobe voice files (A440, A441), each with its own master-T offset (cams.FILES);
    the piece's file and offset are found by its name in premiere/data/step03_voice.json."""
    import live_audit_1127 as la
    offs = la.voice_off()
    paths = {r["name"]: r["path"] for r in json.load(open(os.path.join(rp.P, "data", "step03_voice.json"),
                                                          encoding="utf-8"))["rows"] if r["tr"] == 0}
    cache = {}

    def src_of(path):
        if path not in cache:
            raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                 capture_output=True, check=True).stdout
            cache[path] = np.frombuffer(raw, np.float32)
        return cache[path]
    x = np.zeros(int(live["end"] / FPS * SR) + SR, np.float32)
    for name, f0, f1, ins in live["a1"]:
        src = src_of(paths[name])
        n = round((f1 - f0) / FPS * SR)
        s0, d0 = round(ins * SR), round(f0 / FPS * SR)
        seg = src[s0:s0 + n]
        x[d0:d0 + len(seg)] = seg
    words = []
    for w in json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8")):
        for name, f0, f1, ins in live["a1"]:
            off = offs[name]
            s0, s1 = w["T0"] - off, w["T1"] - off
            e = ins + (f1 - f0) / FPS
            if s0 < e and s1 > ins:
                t0 = f0 / FPS + max(s0, ins) - ins
                t1 = f0 / FPS + min(s1, e) - ins
                words.append({"start": round(t0, 3), "end": round(t1, 3), "word": w["w"].strip(), "spk": w.get("spk")})
    words.sort(key=lambda w: w["start"])
    return x, words


def read_live():
    """pause_read.jsx on the episode's sequence, read only (its project need not be the active one)."""
    return ro_state.ro_call(open(os.path.join(rp.P, "pause_read.jsx"), encoding="utf-8").read(), cfg())


def analyse(live):
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    os.makedirs(OUT, exist_ok=True)
    x, words = live_voice(live)
    (np.clip(x, -1, 1) * 32767).astype("<i2").tofile(os.path.join(OUT, "audio16k.raw"))
    vad = get_speech_timestamps(x, VadOptions(threshold=0.5, min_speech_duration_ms=30, min_silence_duration_ms=100,
                                              speech_pad_ms=0))
    json.dump([[round(v["start"] / SR, 3), round(v["end"] / SR, 3)] for v in vad], open(os.path.join(OUT, "vad.json"), "w"))
    json.dump([{"start": 0, "end": live["end"] / FPS, "text": "", "words": words}], open(os.path.join(OUT, "asr.json"), "w",
              encoding="utf-8"), ensure_ascii=False)
    json.dump({"fps": FPS, "duration": live["end"] / FPS}, open(os.path.join(OUT, "meta.json"), "w"))
    return words


def piece_at(a1, f, end=False):
    """(A1 piece, source seconds) at timeline frame f (for an end frame, the piece that ends there)."""
    for name, f0, f1, ins in a1:
        if (f0 < f <= f1) if end else (f0 <= f < f1):
            return [name, ins, round(ins + (f - f0) / FPS, 4)]
    return None


def protected(live):
    out = [(0, round(OPEN * FPS)), (live["last_word"], live["end"] + 1)]
    out += [(f0, f1) for _, f0, f1 in live["sfx"]]
    out += [(f0 - 2, f1 + 2) for _, f0, f1 in live["flash"]]
    first = {}
    for t, name, f0, f1, ins in live["anim"]:   # the slide-in is on the piece with the earliest source in point
        k = (t, name)
        if k not in first or ins < first[k][2]:
            first[k] = (f0, f1, ins)
    out += [(f0 + 1, f0 + ANIM) for f0, f1, _ in first.values()]
    return sorted(out)


def subtract(a, b, blocks):
    parts = [(a, b)]
    for p0, p1 in blocks:
        nxt = []
        for q0, q1 in parts:
            if p1 <= q0 or p0 >= q1:
                nxt.append((q0, q1))
                continue
            if p0 > q0:
                nxt.append((q0, p0))
            if p1 < q1:
                nxt.append((p1, q1))
        parts = nxt
    return parts


def tight_cuts(ed, words):
    """auto_edit's 'tight' cut with the breath taken too. With the Adobe Podcast voice the room is about -80 dB, so
    auto_edit's sound edge (room + 6 dB) runs through the in-breath before the next phrase and 0.3~0.5 s of breath stays
    in every pause. Here the edges are where the sound falls BREATH dB under the speech median; 레퍼런스 채널 dropped
    breath-only pieces too (drop_tiny.jsx). Voiced frames within VOICED dB of the speech level, loud frames and whole
    recognised words in the pause still stay."""
    db, sp = ed.db, ed.speech(0.0, len(ed.x) / SR)
    med = float(np.median(np.concatenate([db[int(s * 100):int(e * 100)] for s, e in sp])))
    thr = med - BREATH

    def edge(f, step):   # last frame from f (10 ms) in direction step that is still sound, across dips under 30 ms
        return ae.walk(db, f, step, thr, limit=30)

    out = []
    for (s0, e0), (s1, e1) in zip(sp, sp[1:]):
        if s1 - e0 <= ae.PAUSE_MIN["tight"]:
            continue
        c0 = max(e0, edge(int(e0 * 100), +1) / 100) + ae.AC_AFTER
        c1 = min(s1, edge(int(s1 * 100), -1) / 100) - ae.AC_BEFORE
        if c1 - c0 < ae.CUT_MIN:
            continue
        frs = list(range(int((c0 - 0.15) * 100), int((c1 + 0.15) * 100) + 1))
        nc = ae.nccf_max(ed.x, frs)
        blocks = [(f / 100 - ae.VOICE_PAD, f / 100 + ae.VOICE_PAD) for k, f in enumerate(frs) if nc[k] >= 0.6 and db[f] >= med - VOICED]
        blocks += [(f / 100 - ae.LOUD_PAD, f / 100 + ae.LOUD_PAD) for f in frs if db[f] >= med - 2]
        # a recognised word inside the pause stays only if there is sound under it (whisper often slides a phrase's
        # first word back into the silence before it)
        blocks += [(w["start"] - ae.WORD_PAD, w["end"] + ae.WORD_PAD) for w in words
                   if w["end"] - w["start"] < 0.8 and w["start"] >= c0 - 0.02 and w["end"] <= c1 + 0.02
                   and db[int(w["start"] * 100):int(w["end"] * 100) + 1].max(initial=-120) >= thr]
        best = None
        for p0, p1 in ae.subtract((c0, c1), sorted(blocks)):
            q0, q1 = ed.ceilf(p0), ed.floorf(p1)
            if q1 - q0 >= ae.CUT_MIN - 1e-6 and (best is None or q1 - q0 > best[1] - best[0]):
                best = (round(q0, 3), round(q1, 3), "쉼")
        if best:
            out.append(best)
    return out


def plan():
    live = read_live()
    words = analyse(live)
    live["last_word"] = round((words[-1]["end"] + END_PAD) * FPS)
    ed = ae.Edit(OUT, {"pause": "tight"})
    raw = tight_cuts(ed, words)
    blocks = protected(live)
    fixed_src = [(a - OFF, b - OFF) for a, b in FIXED]
    a1 = live["a1"]
    junction = []   # timeline frames where the source jumps over words fix_cuts.py took out
    for (n0, f00, f01, i0), (n1, f10, f11, i1) in zip(a1, a1[1:]):
        e0 = i0 + (f01 - f00) / FPS
        if f01 == f10 and any(e0 - 0.3 <= fa <= e0 + 0.3 and i1 - 0.3 <= fb <= i1 + 0.3 for fa, fb in fixed_src):
            junction.append(f01)
    cuts, log = [], []
    for c0, c1, why in raw:
        if why != "쉼":
            continue
        prev = max((w for w in words if w["end"] <= c0 + 0.05), key=lambda w: w["end"], default=None)
        nxt = min((w for w in words if w["start"] >= c1 - 0.05), key=lambda w: w["start"], default=None)
        keep_more, note = 0.0, ""
        a, b = round(c0 * FPS), round(c1 * FPS)
        if any(a - 15 <= j <= b + 15 for j in junction):
            keep_more, note = REMOVED - 0.20, "말 뺀 자리"
        elif prev and nxt and prev["spk"] and nxt["spk"] and prev["spk"] != nxt["spk"]:
            keep_more, note = TURN - 0.20, "화자 바뀜"
        b = round((c1 - keep_more) * FPS)
        for p0, p1 in subtract(a, b, blocks):
            if p1 - p0 < 5:
                continue
            pa, pb = piece_at(a1, p0), piece_at(a1, p1, end=True)
            if not pa or not pb:
                continue
            cuts.append({"a": p0, "b": p1, "n": p1 - p0, "pa": pa, "pb": pb, "note": note})
            log.append(f"{p0 / FPS // 60:.0f}:{p0 / FPS % 60:05.2f} -{(p1 - p0) / FPS:.2f}s {note:5s} "
                       f"{prev['word'] if prev else ''} / {nxt['word'] if nxt else ''}")
    data = {**cfg(), "cuts": cuts, "end": live["end"], "music_track": 3, "target": {"v": [], "a": []}}
    json.dump(data, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(os.path.join(OUT, "plan.txt"), "w", encoding="utf-8").write("\n".join(log) + "\n")
    gone = sum(c["n"] for c in cuts)
    print(f"{len(cuts)} cuts, {gone / FPS:.1f} s of {live['end'] / FPS:.1f} s "
          f"({sum(1 for c in cuts if c['note'] == '화자 바뀜')} at a change of speaker, "
          f"{sum(1 for c in cuts if c['note'] == '말 뺀 자리')} where words were taken out)")
    return data


def apply():
    data = json.load(open(DATA, encoding="utf-8"))
    print(rp.call('app.project.save(); "saved"'))
    dst = os.path.join(os.path.dirname(data["proj"]), "백업", BACKUP)
    if not os.path.exists(dst):
        shutil.copy2(data["proj"], dst)
        print("backup", dst)
    print(run("pause_apply", data, 3000))


if __name__ == "__main__":
    if "--apply" in sys.argv:
        apply()
    else:
        plan()
