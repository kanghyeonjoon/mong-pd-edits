"""Where the live edit says something the plan does not, or leaves out something it does (read only): the words
re-transcribed from the live voice (listen_live.py) against every spoken line of spec.TURNS, matched as text. Extra
speech is where a retake's start, the crew or a doubled phrase may have stayed in (11편's seven fixes were all of this
kind); missing speech is where a cut may have taken a word.

Usage: python3 heard_vs_script.py [min chars, default 3]
"""
import difflib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import spec  # noqa: E402


def norm(t):
    return re.sub(r"[\s.,!?·“”‘’\"'()~…|\-]", "", t)


def tc(s):
    return f"{int(s // 60)}:{s % 60:05.2f}"


def main():
    least = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    words = json.load(open(os.path.join(W, "work", "pause", "live_words.json"), encoding="utf-8"))
    said = "".join(norm(l["say"]) for _, _, lines in spec.TURNS for l in lines)
    heard, wid = "", []
    for k, w in enumerate(words):
        n = norm(w["word"])
        heard += n
        wid += [k] * len(n)
    sm = difflib.SequenceMatcher(None, said, heard, autojunk=False)
    for op, a0, a1, b0, b1 in sm.get_opcodes():
        if op == "equal":
            continue
        extra, gone = heard[b0:b1], said[a0:a1]
        if max(len(extra), len(gone)) < least:
            continue
        if b1 > b0:
            w0, w1 = words[wid[b0]], words[wid[b1 - 1]]
            at = f"{tc(w0['start'])}-{tc(w1['end'])}"
        else:
            w = words[wid[min(b0, len(wid) - 1)]]
            at = f"~{tc(w['start'])}"
        ctx0 = "".join(w["word"] for w in words[max(0, wid[min(b0, len(wid) - 1)] - 4):wid[min(b0, len(wid) - 1)]])
        print(f"{at:24s} {op:8s} heard [{extra}] script [{gone}]   ..{ctx0[-20:]}")


if __name__ == "__main__":
    main()
