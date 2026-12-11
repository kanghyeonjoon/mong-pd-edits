"""Where the same words are on screen twice (레퍼런스 채널 rule: one utterance, one caption).

Reads analysis/edit_plan.json and lists
  - every moment two text layers are visible together (caption bar, emphasis + tag, question bar, panel title and
    items, the ending line), with how much of their wording they share;
  - neighbouring captions that repeat each other within two seconds.
Shared wording is the share of the shorter text's letter pairs found in the other (spaces, marks, numbers dropped).
"""
import json
import os
import re
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEAD = 0.15
END_THANKS = 2.0


def norm(t):
    return re.sub(r"[^가-힣A-Za-z0-9]", "", re.sub(r"[①-⑳]", "", t or ""))


def shared(a, b):
    a, b = norm(a), norm(b)
    if len(a) < 2 or len(b) < 2:
        return 0.0
    pa = {a[i:i + 2] for i in range(len(a) - 1)}
    pb = {b[i:i + 2] for i in range(len(b) - 1)}
    return len(pa & pb) / min(len(pa), len(pb))


def layers(plan):
    L = plan["lines"]
    q_starts = sorted(ln["t0"] - LEAD for ln in L if ln["k"] == "Q")

    def upto_q(a, b):
        return min([b] + [q for q in q_starts if a < q < b])
    p_starts = sorted(p["t0"] - LEAD for p in plan["panels"])

    def upto_panel(a, b):
        return min([b] + [q for q in p_starts if a < q < b])
    # as render_preview: the ending line stands in for a last "감사합니다."
    thanks = L[-1] if L[-1]["k"] == "L" and norm(L[-1]["text"]) == "감사합니다" else None
    out = []
    for k, ln in enumerate(L):
        if ln is thanks:
            continue
        if ln["k"] in ("L", "W"):
            out.append(("자막", ln["show0"], upto_q(ln["show0"], ln["show1"]), ln["text"], k))
        elif ln["k"] == "E":
            b = upto_panel(ln["show0"], upto_q(ln["show0"], ln["show1"]))
            out.append(("강조", ln["show0"], b, ln["text"].replace("||", " ").replace("|", " "), k))
            if ln.get("tag"):
                out.append(("태그", ln["show0"], b, ln["tag"], k))
        elif ln["k"] == "Q":
            nxt = next((x for x in L[k + 1:] if x["t0"] > ln["t0"] + 0.01), None)
            out.append(("질문", ln["t0"] - LEAD, (nxt["t0"] - LEAD) if nxt else ln["show1"], ln["bar"], k))
    for p in plan["panels"]:
        out.append(("패널제목", p["t0"] - LEAD, p["t1"], p["title"], None))
        for it in p["items"]:
            out.append(("패널항목", it["t0"], p["t1"], it["text"], None))
    t_last = L[-1]["t1"]
    out.append(("엔딩", thanks["show0"] if thanks else t_last + 0.3, t_last + END_THANKS, "시청해 주셔서 감사합니다!", None))
    return out


def mmss(t):
    return f"{int(t // 60)}:{t % 60:05.2f}"


def main(min_share=0.5):
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    ls = layers(plan)
    print("== 같은 시간에 보이는 글자 층 (공유 비율 높은 순)")
    rows = []
    for i, a in enumerate(ls):
        for b in ls[i + 1:]:
            if a[4] is not None and a[4] == b[4]:
                continue   # an emphasis and its own tag
            t0, t1 = max(a[1], b[1]), min(a[2], b[2])
            if t1 - t0 < 0.04:
                continue
            rows.append((shared(a[3], b[3]), t0, t1, a, b))
    for s, t0, t1, a, b in sorted(rows, key=lambda r: (-r[0], r[1])):
        if s < min_share and not {"강조", "자막"} <= {a[0], b[0]}:
            continue
        print(f"{s:4.2f} {mmss(t0)}~{mmss(t1)} ({t1 - t0:4.1f}s) [{a[0]}] {a[3]}  //  [{b[0]}] {b[3]}")
    print("\n== 이어서 다시 나오는 같은 말 (2초 안)")
    seq = sorted((x for x in ls if x[0] in ("자막", "강조", "질문", "엔딩")), key=lambda x: x[1])
    for a, b in zip(seq, seq[1:]):
        if b[1] - a[2] < 2.0:
            s = shared(a[3], b[3])
            if s >= min_share:
                print(f"{s:4.2f} {mmss(a[1])} [{a[0]}] {a[3]}  ->  {mmss(b[1])} [{b[0]}] {b[3]}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.5)
