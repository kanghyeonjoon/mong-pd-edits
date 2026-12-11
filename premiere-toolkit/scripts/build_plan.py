"""Turn spec.py into a timed edit plan (analysis/edit_plan.json).

Master time T = 1S7A camera seconds (cams.py). Output time t = edited sequence seconds.
"""
import difflib
import json
import os
import re
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402
import fonts  # noqa: E402
import spec  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FPS = 25
PRE, POST = 0.16, 0.26          # padding around speech islands
PAUSE_IN_TURN = 0.45            # longer pauses inside a turn become this
PAUSE_TURN = getattr(spec, "PAUSE_TURN", 0.40)   # pause at a speaker change (15·16편: 0.30, user 10-31 "화자가 바뀌는 곳은 0.3초")
PAUSE_SECTION = 0.85            # pause before a section title
# clean cut: a silence inside an island that the speech detector holds below 0.25 for this long is
# shortened. The detector lags ~0.15 s behind the end of speech, so keeping 0.06 s after the run
# start and 0.20 s before its end leaves about 0.4 s of real pause.
CLEAN_MIN, CLEAN_TAIL, CLEAN_HEAD = 0.50, 0.06, 0.20
LEAD = 0.15                     # render_preview: a full shot or panel comes in this long before its line
BROLL_JOIN = 1.5                # a photo ending this close before the next photo, question or panel runs on to it
SR = 16000
MIC = tuple(cams.mic_sources())   # main mic (원장A A cam), offset in T
_mic, _vad = {}, []


def norm(s):
    s = s.replace("4가지", "네가지").replace("3가지", "세가지").replace("5가지", "다섯가지").replace("2가지", "두가지")
    s = s.replace("C", "씨")
    s = s.replace("사귀", "4기").replace("사기", "4기")   # whisper hears 4기 as 사기 / 사귀
    return re.sub(r"[\s\.,\?\!'\"·~\-:|()=≠①②③④]", "", s)


def load_words():
    ws = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
    keep = []
    for w in ws:
        if any(a <= w["T0"] < b for a, b in spec.WORD_DROP):
            continue
        # whisper stretches a word over a pause next to it (the first word of a chunk starts early, the last one
        # ends late): a long word is trimmed to the speech the detector hears inside it
        if w["T1"] - w["T0"] > 0.6:
            w["T0"], w["T1"] = speech_inside(w["T0"], w["T1"])
        keep.append(w)
    for t0, t1, word in spec.WORD_FIX:
        keep.append({"T0": t0, "T1": t1, "w": " " + word, "fix": True})
    keep.sort(key=lambda r: r["T0"])
    return keep


def silent_runs(T0, T1):
    """(start, end) master times inside [T0, T1] where the main mic's speech probability < 0.25 (whole-file track)."""
    key, off, _ = next(m for m in MIC if 0 <= T0 - m[1] <= m[2])
    o, p = vad_track(key, off)
    hop = 512 / SR
    runs, start = [], None
    for k in range(max(0, int((T0 - o) / hop)), min(len(p), int((T1 - o) / hop) + 1)):
        ti = o + k * hop
        if p[k] < 0.25 and start is None:
            start = ti
        elif p[k] >= 0.25 and start is not None:
            runs.append((start, ti))
            start = None
    return runs


def speech_inside(T0, T1):
    """The part of [T0, T1] the detector hears as speech (first to last frame above 0.5, plus its lag at the end);
    the same span when it hears none."""
    key, off, _ = next(m for m in MIC if 0 <= T0 - m[1] <= m[2])
    o, p = vad_track(key, off)
    hop = 512 / SR
    ks = [k for k in range(max(0, int((T0 - o) / hop)), min(len(p), int((T1 - o) / hop) + 1)) if p[k] > 0.5]
    if not ks:
        return T0, T1
    return round(max(T0, o + ks[0] * hop), 3), round(min(T1, o + (ks[-1] + 1) * hop + 0.06), 3)


_track = {}


def vad_track(key, off):
    """Speech probability of a whole main-mic file (Silero, 32 ms hop), cached in analysis/."""
    if key not in _track:
        cache = os.path.join(W, "analysis", f"vad_{key}.npy")
        if os.path.exists(cache):
            p = np.load(cache)
        else:
            if not _vad:
                from faster_whisper.vad import get_vad_model
                _vad.append(get_vad_model())
            with wave.open(os.path.join(W, "audio", key + "_16k.wav"), "rb") as f:
                x = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768.0
            p = _vad[0](x[:len(x) // 512 * 512]).reshape(-1)
            np.save(cache, p)
        _track[key] = (off, p)
    return _track[key]


def speech_edge(T, direction, limit):
    """From master time T, the end (direction +1) or start (-1) of the speech the detector hears there, not past
    limit. None when T is already quiet (no speech within 0.1 s after T for an end, at T for a start)."""
    key, off, _ = next(m for m in MIC if 0 <= T - m[1] <= m[2])
    o, p = vad_track(key, off)
    hop = 512 / SR
    k = int((T - o) / hop)
    if direction > 0:
        if not any(p[k:k + 4] > 0.5):
            return None
        while k < len(p) - 1 and p[k] > 0.3 and o + k * hop < limit:
            k += 1
        return min(o + k * hop, limit)
    if p[min(k, len(p) - 1)] <= 0.3:
        return None
    while k > 0 and p[k - 1] > 0.3 and o + (k - 1) * hop > limit:
        k -= 1
    return max(o + k * hop, limit)


TURN_KEEP = getattr(spec, "TURN_KEEP", 1.3)   # a speaker change with less than this between the words keeps its natural pause (no cut)


def onset_between(T0, T1, direction):
    """A speech run that starts (direction +1: the first one after T0) or ends (-1: the last one before T1) inside
    [T0, T1] after (before) at least 0.1 s the detector hears as quiet: the next speaker's first sound, or the
    previous take's last one, which a cut's padding must not take in. Its onset (or end) time, else None."""
    key, off, _ = next(m for m in MIC if 0 <= T0 - m[1] <= m[2])
    o, p = vad_track(key, off)
    hop = 512 / SR
    ks = range(max(1, int((T0 - o) / hop)), min(len(p) - 1, int((T1 - o) / hop) + 1))
    quiet = 0
    for k in (ks if direction > 0 else reversed(ks)):
        if p[k] < 0.3:
            quiet += 1
        elif p[k] > 0.5 and quiet * hop >= 0.1:
            return o + k * hop if direction > 0 else o + (k + 1) * hop
        elif p[k] > 0.5:
            quiet = 0
    return None
_pcm = {}


def quietest(T0, T1):
    """Master time of the quietest 20 ms on the main mic in [T0, T1]: where a take restarts without a pause."""
    key, off, _ = next(m for m in MIC if 0 <= T0 - m[1] <= m[2])
    if key not in _pcm:
        with wave.open(os.path.join(W, "audio", key + "_16k.wav"), "rb") as f:
            _pcm[key] = np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768.0
    x, a = _pcm[key], int((T0 - off) * SR)
    best, bt = None, T0
    for k in range(a, int((T1 - off) * SR) - 320, 80):
        e = float((x[k:k + 320] ** 2).mean())
        if best is None or e < best:
            best, bt = e, off + (k + 160) / SR
    return bt


def refine_cuts(islands, turns):
    """Whisper's word times can be off by up to a second at a phrase edge, so a cut placed from them can clip a word.
    A cut between two islands is moved out to where the speech detector says the speech ends and starts, never past
    a word that is not kept (another take, a crew line). A quick speaker change is not cut at all."""
    # words of other takes and crew lines bound a moved cut; WORD_DROP words are mis-timed copies (or lie inside a
    # dropped stretch), so they do not
    kept = {(w.get("src"), w.get("s")) for tr in turns for w in tr["words"]}
    raw = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
    foreign = [w for w in raw if (w["src"], w["s"]) not in kept and not any(x <= w["T0"] < y for x, y in spec.WORD_DROP)]
    log = []
    for a, b in zip(islands, islands[1:]):
        if a["src1"] >= b["src0"] - 1e-6:
            continue
        same_source = 0 < b["T0"] - a["T1"] < 30
        between = [w for w in foreign if a["T1"] - 0.05 < w["T0"] < b["T0"] - 0.05] if same_source else []
        if same_source and a["turn"] != b["turn"] and b["T0"] - a["T1"] < TURN_KEEP and not between:
            m = (a["T1"] + b["T0"]) / 2
            log.append(("keep pause", round(a["src1"], 2), round(b["src0"], 2), round(m, 2)))
            a["src1"] = b["src0"] = m
            continue
        ra = max(r1 for _, r1 in turns[a["turn"]]["ranges"]) + 0.3    # never far past the turn's own stretch
        rb = min(r0 for r0, _ in turns[b["turn"]]["ranges"]) - 0.3
        nxt = min((w["T0"] for w in foreign if w["T0"] > a["T1"] - 0.05), default=1e9)
        prv = max((w["T1"] for w in foreign if w["T1"] < b["T0"] + 0.05), default=-1e9)
        prv = max(prv, rb)
        e = speech_edge(a["T1"], +1, min(a["T1"] + 1.0, nxt, ra, b["src0"] if same_source else 1e9))
        if e is not None and e + 0.04 > a["src1"]:
            log.append(("end", round(a["src1"], 2), round(e + 0.04, 2)))
            a["src1"] = e + 0.04
        # the padding after the last word stops before a new sound (the other speaker, a dropped take)
        e0 = e if e is not None else a["T1"]
        on = onset_between(e0, a["src1"], +1)
        if on is not None and on - 0.04 < a["src1"]:
            log.append(("end before a new sound", round(a["src1"], 2), round(max(e0, on - 0.04), 2)))
            a["src1"] = max(e0, on - 0.04)
        s = speech_edge(b["T0"], -1, max(b["T0"] - 1.0, prv, a["src1"] if same_source else -1e9))
        if s is not None and s - 0.06 < b["src0"]:
            log.append(("start", round(b["src0"], 2), round(s - 0.06, 2)))
            b["src0"] = max(s - 0.06, prv, a["src1"] if same_source else -1e9)
        # a take that restarts right after the kept words (no pause): cut at the quietest point between them
        if a["src1"] > nxt - 0.02:
            q = quietest(min(a["T1"], nxt) - 0.1, max(a["T1"], nxt) + 0.3)   # whisper starts the next word early
            log.append(("end at quietest", round(a["src1"], 2), round(q, 2)))
            a["src1"] = q
        if b["src0"] < prv + 0.02 and prv > rb:
            q = quietest(min(prv, b["T0"]) - 0.3, max(prv, b["T0"]) + 0.1)
            log.append(("start at quietest", round(b["src0"], 2), round(q, 2)))
            b["src0"] = q
        s0 = s if s is not None else b["T0"]
        end = onset_between(b["src0"], s0, -1)
        if end is not None and end + 0.04 > b["src0"]:
            log.append(("start after an earlier sound", round(b["src0"], 2), round(min(s0, end + 0.04), 2)))
            b["src0"] = min(s0, end + 0.04)
        for h in getattr(spec, "HARD_START", []):
            if h - 0.6 < b["T0"] < h + 0.6:
                b["src0"] = max(b["src0"], h)
        # HARD_END (14편, 17편 12-08): a soft false start that runs straight on from the kept words, with no word of its own
        for h in getattr(spec, "HARD_END", []):
            if h - 0.6 < a["T1"] < h + 0.6:
                a["src1"] = min(a["src1"], h)
        if same_source and a["src1"] >= b["src0"]:
            a["src1"] = b["src0"] = (a["src1"] + b["src0"]) / 2
    return log


def align(lines, words):
    """Map each line to (first_word, last_word) indices by char alignment."""
    asr, owner = "", []
    for i, w in enumerate(words):
        c = norm(w["w"])
        asr += c
        owner += [i] * len(c)
    txt, line_of = "", []
    for li, ln in enumerate(lines):
        c = norm(ln["say"])
        txt += c
        line_of += [li] * len(c)
    sm = difflib.SequenceMatcher(None, txt, asr, autojunk=False)
    hit = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            hit.setdefault(line_of[a + k], []).append(owner[b + k])
    out = []
    for li in range(len(lines)):
        h = hit.get(li)
        out.append((min(h), max(h)) if h and len(h) >= max(1, len(norm(lines[li]["say"])) // 4) else None)
    # interpolate gaps
    for li, v in enumerate(out):
        if v is None:
            prev = next((out[j][1] for j in range(li - 1, -1, -1) if out[j]), -1)
            nxt = next((out[j][0] for j in range(li + 1, len(out)) if out[j]), len(words))
            a = min(prev + 1, len(words) - 1)
            out[li] = (a, max(a, nxt - 1))
            lines[li]["interp"] = True
    return out


def split_T(ws, snippet):
    """Start of the word where the spoken words reach snippet: a two-part emphasis's second part comes in there."""
    s = norm(snippet)
    for i in range(len(ws)):
        if "".join(norm(w["w"]) for w in ws[i:]).startswith(s):
            return ws[i]["T0"]
    raise SystemExit("split not found: " + snippet)


MERGE_WIDTH = 1000  # px of a merged caption at the 40 px dialogue size (기획안9's widest line is 990 px, never shrunk)
MERGE_SECONDS = 6.0
# 13편 (solo, captions written at 46 px from the start): the spec's lines are the intended units; only a fragment
# (under 1 s on screen, or six letters or fewer) joins its neighbour, and only within 860 px at 46 px (11편's widest
# polished line was 941 px)
SOLO_MERGE_WIDTH, SOLO_FRAGMENT_S, SOLO_FRAGMENT_LETTERS = 860, 1.0, 6


def merge_captions(lines):
    """Join consecutive normal captions of one speaker into one, as 기획안9 reads (clause-sized lines).

    Only within a sentence: a caption ending in . ? ! stays the end of its line. Runs after panels and
    photos took their anchors, so their times are unaffected.
    """
    out = []
    for ln in lines:
        prev = out[-1] if out else None
        listed = (ln.get("text") or " ").lstrip()[:1] in "①②③④⑤⑥⑦⑧⑨"   # a numbered list item keeps its own caption
        if getattr(spec, "SOLO", False) or getattr(spec, "TIGHT", False):
            frag = lambda x: (x["show1"] - x["show0"] < SOLO_FRAGMENT_S
                              or len(x["text"].replace(" ", "")) <= SOLO_FRAGMENT_LETTERS)
            # captions carry no final period here, so a sentence end is read from the ending (…요, …다, …죠, …까)
            join = (prev and prev["k"] == "L" and ln["k"] == "L" and prev["turn"] == ln["turn"] and not listed
                    and ln["show0"] - prev["show1"] <= 0.05
                    and not re.search(r"(요|다|죠|까|[.?!])$", prev["text"].rstrip())
                    and (frag(prev) or frag(ln)) and not (prev.get("acc") and ln.get("acc"))
                    and fonts.width(prev["text"].rstrip() + " " + ln["text"].lstrip(), "NanumSquareB", 46) <= SOLO_MERGE_WIDTH)
        else:
            join = (prev and prev["k"] == "L" and ln["k"] == "L" and prev["turn"] == ln["turn"] and not listed
                    and ln["show0"] - prev["show1"] <= 0.05 and not prev["text"].rstrip().endswith((".", "?", "!"))
                    and fonts.width(prev["text"].rstrip() + " " + ln["text"].lstrip(), "NanumSquareB", 40) <= MERGE_WIDTH
                    and ln["show1"] - prev["show0"] <= MERGE_SECONDS)
        if join:
            prev.update(text=prev["text"].rstrip() + " " + ln["text"].lstrip(), say=prev["say"] + " " + ln["say"],
                        T1=ln["T1"], t1=ln["t1"], show1=ln["show1"], acc=prev.get("acc") or ln.get("acc"))
            if ln.get("interp"):
                prev["interp"] = True
            continue
        out.append(dict(ln))
    return out


def trim_junctions(islands, turns, title_starts):
    """TIGHT_USER (15편~, user 11-27): the pause where two islands meet is cut down to the sound as well, the way the
    user cut 14편 by hand: KEEP_A after the last sound of one island and KEEP_B before the first sound of the next,
    TURN (after, before) where the speaker changes (user 10-31: 0.3 s at a speaker change), SECTION before a section
    title. Only silence comes out: an edge inside sound, or with voiced frames under it, stays where it is."""
    import tight_energy as te
    ed = te.edit()
    db = ed.db
    med, thr = te.levels(ed)
    off = MIC[0][1]
    cfg = spec.TIGHT_USER
    turn_keep = cfg.get("turn", (0.12, 0.18))
    sec_keep = cfg.get("section", (0.08, 0.12))

    def fr(T):
        return int(round((T - off) * 100))

    def voiced(f0, f1):
        frs = list(range(max(0, f0), min(len(db), f1)))
        if not frs:
            return []
        nc = te.ae.nccf_max(ed.x, frs)
        return [f for k, f in enumerate(frs) if nc[k] >= 0.6 and db[f] >= med - te.VOICED]

    log = []
    for prev, isl in zip(islands, islands[1:]):
        f1 = fr(prev["src1"])
        g = f1 - 1
        while g > fr(prev["src0"]) and db[g] < thr:
            g -= 1
        tail_end = (g + 1) / 100 + off          # end of the last sound frame of prev
        f0 = fr(isl["src0"])
        h = f0
        while h < fr(isl["src1"]) - 1 and db[h] < thr:
            h += 1
        head = h / 100 + off                    # start of the first sound frame of isl
        if turns[prev["turn"]]["spk"] != turns[isl["turn"]]["spk"]:
            ka, kb, why = turn_keep[0], turn_keep[1], "turn"
        elif any(abs(isl["T0"] - s) < 0.4 for s in title_starts):
            ka, kb, why = sec_keep[0], sec_keep[1], "section"
        else:
            ka, kb, why = te.KEEP_A, te.KEEP_B, "in"
        new1 = min(prev["src1"], tail_end + ka)
        v = voiced(fr(new1), f1)
        if v:
            new1 = max(new1, (max(v) + 1) / 100 + off + te.VOICE_PAD)
        new0 = max(isl["src0"], head - kb)
        v = voiced(f0, fr(new0))
        if v:
            new0 = min(new0, min(v) / 100 + off - te.VOICE_PAD)
        new1, new0 = min(new1, prev["src1"]), max(new0, isl["src0"])
        if prev["src1"] - new1 > 0.005 or new0 - isl["src0"] > 0.005:
            log.append({"why": why, "T": round(prev["src1"], 3), "tail": round(prev["src1"] - new1, 3),
                        "head": round(new0 - isl["src0"], 3)})
            prev["src1"], isl["src0"] = new1, new0
    print(f"junctions trimmed {len(log)} ({sum(x['tail'] + x['head'] for x in log):.1f}s)")
    return log


def main():
    words = load_words()
    turns = []
    for ti, (spk, ranges, lines) in enumerate(spec.TURNS):
        tw = [w for w in words if any(a <= w["T0"] < b for a, b in ranges)]
        if not tw:
            raise SystemExit(f"turn {ti} has no words")
        idx = align(lines, tw)
        for ln, (a, b) in zip(lines, idx):
            ln["T0"], ln["T1"] = tw[a]["T0"], tw[b]["T1"]
            if ln.get("at"):
                ln["part_T"] = [split_T(tw[a:b + 1], x) for x in ([ln["at"]] if isinstance(ln["at"], str) else ln["at"])]
        turns.append({"spk": spk, "ranges": ranges, "lines": lines, "words": tw})

    # speech islands (contiguous source spans)
    islands = []
    for ti, tr in enumerate(turns):
        # one island per kept stretch of the turn; its pauses are shortened by the clean cut below (speech
        # detector), since whisper's word times cannot place a pause reliably
        for r0, r1 in tr["ranges"]:
            ws = [w for w in tr["words"] if r0 <= w["T0"] < r1]
            if ws:
                islands.append({"turn": ti, "T0": min(w["T0"] for w in ws), "T1": max(w["T1"] for w in ws)})
    title_starts = {round(ln["T0"], 3) for tr in turns for ln in tr["lines"] if ln["k"] == "E" and ln["style"] == "title"}
    # source in/out with padding, and output placement
    t = 0.0
    for i, isl in enumerate(islands):
        prev = islands[i - 1] if i else None
        nxt = islands[i + 1] if i + 1 < len(islands) else None
        if prev is None:
            pre = 0.5
        else:
            gap = isl["T0"] - prev["T1"]
            target = PAUSE_TURN if prev["turn"] != isl["turn"] else PAUSE_IN_TURN
            if any(abs(isl["T0"] - s) < 0.4 for s in title_starts):
                target = PAUSE_SECTION
            pause = min(gap, target) if gap > 0 else 0.0
            pre = min(pause * 0.4, PRE + 0.1)
            prev_post = pause - pre
            prev["src1"] = prev["T1"] + prev_post
            t = prev["t0"] + (prev["src1"] - prev["src0"])
        isl["src0"] = isl["T0"] - pre
        for h in getattr(spec, "HARD_START", []):
            if h - 0.6 < isl["T0"] < h + 0.6:
                isl["src0"] = max(isl["src0"], h)
        isl["t0"] = t
        if nxt is None:
            isl["src1"] = isl["T1"] + 1.2
    edge_log = refine_cuts(islands, turns)
    # clean cut: shorten long silences inside islands (word times alone miss most of them)
    cut_log, split = [], []
    tight = None
    if getattr(spec, "SOLO", False) or getattr(spec, "TIGHT", False):   # 13편~: 레퍼런스 채널 tight pauses from the start (tight_source.py)
        tight = json.load(open(os.path.join(W, "analysis", "tight_cuts.json")))
    for isl in islands:
        cur = dict(isl)
        if tight is not None:
            runs = [(a, b) for a, b in tight if isl["T0"] + 0.05 < a and b < isl["T1"] - 0.05]
            min_piece = getattr(spec, "MIN_PIECE", 0.0)
            if min_piece and getattr(spec, "TIGHT_USER", None) is not None:   # 15편~ (11-27): tight_energy.settle
                import tight_energy as te
                runs, cur["src0"], cur["src1"] = te.settle(runs, cur["src0"], isl["src1"], te.edit(), MIC[0][1], min_piece)
            elif min_piece:   # 14편: keep a pause whose cut would leave a piece that flashes by between two cuts
                kept, start = [], cur["src0"]
                for j, (a, b) in enumerate(runs):
                    nxt = runs[j + 1][0] if j + 1 < len(runs) else isl["src1"]
                    if a - start < min_piece or nxt - b < min_piece:
                        continue
                    kept.append((a, b))
                    start = b
                runs = kept
        else:
            runs = [(s0 + CLEAN_TAIL, s1 - CLEAN_HEAD) for s0, s1 in silent_runs(isl["T0"] + 0.1, isl["T1"] - 0.1)
                    if s1 - s0 >= CLEAN_MIN]
        for a, b in runs:
            split.append(dict(cur, src1=a, T1=a))
            cur = dict(cur, src0=b, T0=b)
            cut_log.append({"turn": isl["turn"], "T0": round(a, 3), "T1": round(b, 3), "removed": round(b - a, 3)})
        split.append(cur)
    islands = split
    if getattr(spec, "TIGHT_USER", None) is not None:
        trim_junctions(islands, turns, title_starts)
    last = islands[-1]
    total = last["t0"] + (last["src1"] - last["src0"])
    # snap to frames: islands are laid end to end in whole frames (no gaps/overlaps)
    fpos = 0
    for isl in islands:
        n = round((isl["src1"] - isl["src0"]) * FPS)
        isl["src1"] = isl["src0"] + n / FPS
        isl["t0"] = round(fpos / FPS, 4)
        isl["t1"] = round((fpos + n) / FPS, 4)
        isl["f0"], isl["n"] = fpos, n
        fpos += n

    def to_t(T, side="start"):
        best = None
        for isl in islands:
            if isl["src0"] - 1e-6 <= T <= isl["src1"] + 1e-6:
                return isl["t0"] + (T - isl["src0"])
            if T < isl["src0"]:
                return isl["t0"] if best is None or side == "start" else best
            best = isl["t1"]
        return best

    plan = {"fps": FPS, "duration": round(islands[-1]["t1"], 3), "names": spec.NAMES,
            "islands": islands, "lines": [], "panels": []}
    for ti, tr in enumerate(turns):
        for li, ln in enumerate(tr["lines"]):
            rec = {k: v for k, v in ln.items() if k not in ("T0", "T1")}
            rec.update(turn=ti, spk=tr["spk"], T0=ln["T0"], T1=ln["T1"],
                       t0=round(to_t(ln["T0"] - 0.04), 3), t1=round(to_t(ln["T1"] + 0.02, "end"), 3))
            if ln.get("part_T"):
                rec["part_t"] = [round(to_t(T - 0.04), 3) for T in ln["part_T"]]
            plan["lines"].append(rec)
    # caption display times: hold until the next line of the same turn when close
    L = plan["lines"]
    for i, ln in enumerate(L):
        nxt = L[i + 1] if i + 1 < len(L) else None
        if nxt and nxt["turn"] == ln["turn"] and nxt["t0"] - ln["t1"] < 1.2:
            ln["show1"] = nxt["t0"]
        else:
            ln["show1"] = round(min(ln["t1"] + 0.35, nxt["t0"] if nxt else ln["t1"] + 0.35), 3)
        ln["show0"] = ln["t0"]
    # 15·16편: where the speaker changes, the caption (and its name bar) changes on the camera cut, which comes at the
    # start of the new speaker's island (render_preview.pieces snaps it there): no name over the other face (11편 11-01)
    if getattr(spec, "NODJI", False):
        for prev, ln in zip(L, L[1:]):
            if prev["spk"] == ln["spk"] or prev["turn"] == ln["turn"]:
                continue
            isl = next((x for x in islands if x["turn"] == ln["turn"] and x["t0"] <= ln["t0"] + 1e-6 < x["t1"]), None)
            if isl is None or ln["t0"] - isl["t0"] > 0.25:
                continue
            prev["show1"] = min(prev["show1"], isl["t0"])
            ln["show0"] = isl["t0"]

    def find(snippet, after=0.0):
        s = norm(snippet)
        for ln in L:
            if ln["t0"] >= after - 1e-6 and s in norm(ln["say"]):
                return ln
        raise SystemExit("anchor not found: " + snippet)

    for p in spec.PANELS:
        a = find(p["start"])
        b = find(p["end"], a["t0"])
        items = []
        for text, anc in p["items"]:
            ln = find(anc, a["t0"])
            items.append({"text": text, "t0": ln["t0"]})
        plan["panels"].append({"title": p["title"], "t0": a["t0"], "t1": b["show1"],
                               "items": items, "note": p.get("note"), "spk": a["spk"], "pip": p.get("pip", "F")})
    plan["broll"] = []
    for fn, first, last in getattr(spec, "BROLL", []):
        a = find(first)
        b = find(last, a["t0"])
        rec = {"file": fn, "t0": a["t0"], "t1": round(b["t1"] + 0.1, 3), "what": a["say"]}
        clash = [p["title"] for p in plan["panels"] if p["t0"] - 0.2 < rec["t1"] and p["t1"] > rec["t0"]]
        clash += [ln["bar"] for ln in L if ln["k"] in ("Q", "W") and ln["t0"] < rec["t1"] and ln["show1"] > rec["t0"]]
        if clash:
            raise SystemExit(f"photo {fn} overlaps {clash}")
        # in with the camera cut of its first line (LEAD early), so no blink of the one-shot comes before it
        rec["t0"] = round(rec["t0"] - LEAD, 3)
        plan["broll"].append(rec)
    # a photo runs on into the next photo, question shot or panel rather than leave the speaker on screen for a
    # moment between them (레퍼런스 채널: no short middle shot between a photo and a panel)
    starts = sorted([br["t0"] for br in plan["broll"]] + [p["t0"] - LEAD for p in plan["panels"]] +
                    [ln["t0"] - LEAD for ln in L if ln["k"] in ("Q", "W")])
    for rec in plan["broll"]:
        nxt = [x for x in starts if rec["t1"] - 1e-6 <= x < rec["t1"] + BROLL_JOIN]
        if nxt:
            rec["t1"] = round(min(nxt), 3)
        later = [br["t0"] for br in plan["broll"] if rec["t0"] < br["t0"] < rec["t1"]]
        if later:   # the next photo's first line starts before this one's last word is out
            rec["t1"] = min(later)
    plan["clean_cuts"] = cut_log
    plan["lines"] = L = merge_captions(L)
    json.dump(plan, open(os.path.join(W, "analysis", "edit_plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    # human-readable review list
    with open(os.path.join(W, "analysis", "edit_plan.txt"), "w", encoding="utf-8") as f:
        f.write(f"총 길이 {plan['duration'] / 60:.1f}분, 섬 {len(islands)}개\n")
        for ln in L:
            mark = "?" if ln.get("interp") else " "
            body = ln.get("text") or ln.get("bar") or ln["say"]
            f.write(f"{mark}{ln['k']} {ln['spk']} t={ln['t0']:7.2f}-{ln['show1']:7.2f} T={ln['T0']:7.2f} | {body}\n")
    print(f"duration {plan['duration']:.2f}s ({plan['duration'] / 60:.1f} min), islands {len(islands)}, "
          f"lines {len(L)}, interpolated {sum(1 for x in L if x.get('interp'))}, "
          f"clean cuts {len(cut_log)} ({sum(c['removed'] for c in cut_log):.1f}s), "
          f"cuts moved to the speech edges {sum(1 for x in edge_log if x[0] != 'keep pause')}, "
          f"speaker changes kept whole {sum(1 for x in edge_log if x[0] == 'keep pause')}")
    json.dump(edge_log, open(os.path.join(W, "analysis", "edge_log.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
