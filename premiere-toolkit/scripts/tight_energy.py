"""Pause cuts the way the user cut 14편 by hand (2026-11-21, 370 cuts, 85 s; user 11-27 "기준 바꿔 다시 빌드"), for
build_plan.py (TIGHT): in the Adobe Podcast voice (room about -80 dB) a pause is every stretch where the sound stays
more than SIL dB under the speech median; one longer than KEEP_A + KEEP_B + CUT_MIN is cut down to KEEP_A after the
sound and KEEP_B before the next sound (the user's own cuts kept a median 0.06 s on each side, and left no pause over
0.35 s). Silero speech detection, which the 레퍼런스 채널 'tight' cut (tight_source.py) walks, runs over most pauses under
0.5 s, so this works on the sound level itself. Voiced frames (periodic, within VOICED dB of the speech level) and
recognised words with sound under them stay; a sound blip of BRIDGE frames or less inside a pause is part of it.

Usage: asr-venv python tight_energy.py   (after tight_source.py made work/tight) -> analysis/tight_cuts.json
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402
import pause_plan as pp  # noqa: E402
import spec  # noqa: E402

ae = pp.ae
T = getattr(spec, "TIGHT_USER", {})
KEEP_A = T.get("keep_a", 0.06)    # s kept after the sound ends
KEEP_B = T.get("keep_b", 0.06)    # s kept before the next sound
CUT_MIN = T.get("cut_min", 0.04)  # shortest cut (one frame)
SIL = T.get("sil", 22)            # dB under the speech median where a pause is
VOICED = 25
VOICE_PAD = 0.04
BRIDGE = 2                        # 10 ms frames
BREATH_MIN = 0.12                 # an in-breath: this long or more of quiet, unvoiced sound (under the speech level by
BREATH_UNDER = 8                  # this many dB, NCCF under 0.45) with a pause on both sides goes with the pause
BIG = 0.40                        # MIN_PIECE never gives up a cut this long (a short word next to a long pause is fine)


def quiet_runs(db, thr):
    q = db < thr
    # a blip of sound of BRIDGE frames or less between quiet frames belongs to the pause
    i, n = 0, len(q)
    while i < n:
        if q[i]:
            i += 1
            continue
        j = i
        while j < n and not q[j]:
            j += 1
        if 0 < i and j < n and j - i <= BRIDGE:
            q[i:j] = True
        i = j
    runs, i = [], 0
    while i < n:
        if not q[i]:
            i += 1
            continue
        j = i
        while j < n and q[j]:
            j += 1
        runs.append((i, j))
        i = j
    return runs


_CACHE = {}


def edit():
    """the Adobe Podcast voice of work/tight (16 kHz) with its 10 ms levels, loaded once"""
    if "ed" not in _CACHE:
        _CACHE["ed"] = ae.Edit(os.path.join(W, "work", "tight"), {"pause": "tight"})
    return _CACHE["ed"]


def levels(ed):
    """(speech median dB, pause threshold dB)"""
    if id(ed) not in _CACHE:
        sp = ed.speech(0.0, len(ed.x) / pp.SR)
        med = float(np.median(np.concatenate([ed.db[int(s * 100):int(e * 100)] for s, e in sp])))
        _CACHE[id(ed)] = (med, med - SIL)
    return _CACHE[id(ed)]


def breath_as_pause(ed, db, med, thr):
    """db with every in-breath between two pauses pushed under thr (14편: the user cut the breaths with the pauses)."""
    d = db.copy()
    cand = (db >= thr) & (db < med - BREATH_UNDER)
    i, n, k = 0, len(db), 0
    while i < n:
        if not cand[i]:
            i += 1
            continue
        j = i
        while j < n and cand[j]:
            j += 1
        if (j - i) / 100 >= BREATH_MIN and (db[max(0, i - 3):i] < thr).any() and (db[j:j + 3] < thr).any():
            nc = ae.nccf_max(ed.x, list(range(i, j)))
            if (nc < 0.45).mean() >= 0.8:
                d[i:j] = thr - 1
                k += 1
        i = j
    return d, k


def energy_cuts(ed, words):
    med, thr = levels(ed)
    db, nbreath = breath_as_pause(ed, ed.db, med, thr)
    out = []
    for s, e in quiet_runs(db.copy(), thr):
        if s == 0 or e >= len(db):
            continue
        c0, c1 = s / 100 + KEEP_A, e / 100 - KEEP_B
        if c1 - c0 < CUT_MIN:
            continue
        frs = list(range(max(0, int((c0 - 0.1) * 100)), min(len(db), int((c1 + 0.1) * 100) + 1)))
        nc = ae.nccf_max(ed.x, frs)
        blocks = [(f / 100 - VOICE_PAD, f / 100 + VOICE_PAD) for k, f in enumerate(frs)
                  if nc[k] >= 0.6 and ed.db[f] >= med - VOICED]
        blocks += [(w["start"] - ae.WORD_PAD, w["end"] + ae.WORD_PAD) for w in words
                   if w["end"] - w["start"] < 0.8 and w["start"] >= c0 - 0.02 and w["end"] <= c1 + 0.02
                   and ed.db[int(w["start"] * 100):int(w["end"] * 100) + 1].max(initial=-120) >= thr]
        best = None
        for p0, p1 in ae.subtract((c0, c1), sorted(blocks)):
            q0, q1 = ed.ceilf(p0), ed.floorf(p1)
            if q1 - q0 >= CUT_MIN - 1e-6 and (best is None or q1 - q0 > best[1] - best[0]):
                best = (round(q0, 3), round(q1, 3))
        if best:
            out.append(best)
    print(f"{nbreath} in-breaths go with their pauses")
    return out, thr


def settle(runs, s0, s1, ed, off, min_piece):
    """Cuts inside one island [s0, s1] (master time) so that no kept piece is shorter than min_piece (14편: a piece
    that flashes by between two jump cuts): a short piece with no speech in it (a lip sound or breath between two
    quiet runs, or before the first cut / after the last one) goes out with the cut(s) next to it; otherwise the
    shorter neighbouring cut is given up, unless it is BIG or more (then the short piece stays, as in the user's own
    14편 cuts). Returns (cuts, s0, s1) with the island edges moved past a dropped first / last piece."""
    runs = [list(r) for r in runs]
    med, thr = levels(ed)
    accepted = set()

    def speechless(p0, p1):
        f0, f1 = int(round((p0 - off) * 100)), int(round((p1 - off) * 100))
        if f1 <= f0:
            return True
        seg = ed.db[f0:f1]
        if seg.max() >= med - BREATH_UNDER:
            return False
        nc = ae.nccf_max(ed.x, list(range(f0, f1)))
        return not ((nc >= 0.6) & (seg >= med - VOICED)).any()

    while True:
        bounds = [s0] + [x for r in runs for x in r] + [s1]
        pieces = [(bounds[2 * i], bounds[2 * i + 1]) for i in range(len(runs) + 1)]
        short = [(p[1] - p[0], k) for k, p in enumerate(pieces) if p[1] - p[0] < min_piece and k not in accepted]
        if not short:
            return [tuple(r) for r in runs], s0, s1
        _, k = min(short)
        left = runs[k - 1] if k > 0 else None
        right = runs[k] if k < len(runs) else None
        if left and right and speechless(*pieces[k]):
            runs[k - 1:k + 1] = [[left[0], right[1]]]
            accepted = {a - 1 if a > k else a for a in accepted}
            continue
        if (left is None) != (right is None) and speechless(*pieces[k]):
            if left is None:      # the first piece: the island starts after the cut
                s0 = right[1]
                del runs[0]
            else:                 # the last piece: the island ends at the cut
                s1 = left[0]
                del runs[-1]
            accepted = {a - 1 for a in accepted if a > 0} if left is None else accepted
            continue
        cands = [(r[1] - r[0], j) for j, r in ((k - 1, left), (k, right)) if r and r[1] - r[0] < BIG]
        if not cands:
            accepted.add(k)
            continue
        _, j = min(cands)
        del runs[j]
        accepted = {a - 1 if a > j else a for a in accepted}


def main():
    off = cams.FILES[cams.MIC[0]][1]
    ed = edit()
    words = [{"start": round(w["T0"] - off, 3), "end": round(w["T1"] - off, 3), "word": w["w"].strip()}
             for w in json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8")) if w["T1"] > w["T0"]]
    cuts, thr = energy_cuts(ed, words)
    cuts = [[round(a + off, 3), round(b + off, 3)] for a, b in cuts]
    json.dump(cuts, open(os.path.join(W, "analysis", "tight_cuts.json"), "w"))
    print(f"{len(cuts)} pause cuts, {sum(b - a for a, b in cuts):.1f} s over the whole file (pause under {thr:.1f} dB)")


if __name__ == "__main__":
    main()
