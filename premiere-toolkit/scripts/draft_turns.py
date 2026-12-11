"""Draft spec TURNS from kept ranges and the ASR words (15·16편): one L(say, text) per caption-sized phrase.

Usage: draft_turns.py ranges.py > draft.txt
ranges.py holds RANGES = [(spk, [(T0, T1), ...]), ...]. A phrase ends at a sentence end, at a pause of 0.4 s or more,
or past 15 letters at a word ending that closes a clause; text gets the usual ASR fixes (FIX) and loses its final
period / comma. The draft is then edited by hand (emphasis, questions, panels, wording against the script).
"""
import json
import os
import re
import runpy
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = [("황암", "항암"), ("방암치료", "항암치료"), ("하암", "항암"), ("새끼", "세 끼"), ("임상영상대사학회", "임상영양대사학회"),
       ("영양대사학회", "영양대사학회"), ("국립암 연구소", "국립암연구소"), ("국립아암연구소", "국립암연구소"), ("세계 암 연구 기금", "세계암연구기금"),
       ("주치의사대님", "주치의 선생님"), ("코엔자인 큐텐", "코엔자임큐텐"), ("치대지침", "국제 지침"), ("임상종양격회", "임상종양학회"),
       ("말음식", "날음식"), ("발혈구", "백혈구"), ("약기온", "약 기운"), ("손 닫는", "손 닿는"), ("물과 술로", "물과 솔로"),
       ("물론거려도", "울렁거려도"), ("물론 거림이나", "울렁거림이나"), ("비뇨처럼", "빈혈처럼"), ("거른 시간", "걸은 시간"),
       ("팔이 붙는", "팔이 붓는"), ("백혈구수치", "백혈구 수치"), ("1.4kg", "1.4킬로그램")]
CLOSE = ("고", "서", "며", "면", "는데", "는데요", "지만", "요", "다", "죠", "니까", "까", "게", "도", "께", "는", "은", "를", "을", "에",
         "에는", "에서", "에서는", "으로", "로", ",")


def clean(t):
    t = re.sub(r"\s+", " ", t).strip()
    for a, b in FIX:
        t = t.replace(a, b)
    return re.sub(r"[.,]+$", "", t).strip()


def letters(t):
    return len(re.sub(r"[^가-힣0-9A-Za-z]", "", t))


def main():
    ranges = runpy.run_path(sys.argv[1])["RANGES"]
    words = json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8"))
    out = []
    for spk, rr in ranges:
        tw = [w for w in words if any(a <= w["T0"] < b for a, b in rr)]
        out.append(f'    ("{spk}", {[(a, b) for a, b in rr]}, [')
        cur, prev = [], None
        for w in tw:
            if cur and (prev["T1"] + 0.4 <= w["T0"]):
                out.append(line(cur))
                cur = []
            cur.append(w)
            txt = "".join(x["w"] for x in cur).strip()
            end = w["w"].strip()
            if end.endswith((".", "?", "!")) or (letters(txt) >= 15 and end.rstrip(",").endswith(CLOSE)) or letters(txt) >= 22:
                out.append(line(cur))
                cur = []
            prev = w
        if cur:
            out.append(line(cur))
        out.append("    ]),")
    print("\n".join(out))


def line(ws):
    say = "".join(w["w"] for w in ws).strip()
    text = clean(say)
    t = f"{ws[0]['T0']:.2f}"
    return f'        L("{say}", "{text}"),  # {t}' if text != say else f'        L("{say}"),  # {t}'


if __name__ == "__main__":
    main()
