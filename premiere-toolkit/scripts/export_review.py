"""Export review files: captions SRT and a readable cut list (Korean)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(W, "preview")


def ts(t):
    t = max(0.0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t % 60
    return "%02d:%02d:%06.3f" % (h, m, s)


def mmss(t):
    return "%d:%04.1f" % (int(t // 60), t % 60)


def main():
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    names = plan["names"]
    rows = []
    last = plan["lines"][-1]
    thanks = last if last["k"] == "L" and last["text"].strip(" .!") == "감사합니다" else None
    for ln in plan["lines"]:
        k = ln["k"]
        if ln is thanks:   # render_preview shows the ending line in its place
            rows.append((ln["show0"], ln["t1"] + 2.0, "[엔딩] 시청해 주셔서 감사합니다!"))
        elif k in ("L", "W"):
            rows.append((ln["show0"], ln["show1"], f"{names[ln['spk']][0]}: {ln['text']}"))
        elif k == "Q":
            rows.append((ln["t0"], ln["show1"], f"[질문 바] {ln['bar']}"))
        elif k == "E":
            tag = f"[{ln['tag']}] " if ln.get("tag") else ""
            rows.append((ln["show0"], ln["show1"], f"[강조·{ln['style']}] {tag}{ln['text'].replace('||', '|').replace('|', ' / ')}"))
    for p in plan["panels"]:
        items = " / ".join(i["text"] for i in p["items"])
        rows.append((p["t0"], p["t1"], f"[설명 패널] {p['title']}: {items}"))
    man = os.path.join(W, "work", "broll", "generation_manifest.json")
    scene = {sc["file"]: sc["name"] for sc in json.load(open(man, encoding="utf-8"))["scenes"]} if os.path.exists(man) else {}
    for br in plan.get("broll", []):
        rows.append((br["t0"], br["t1"], f"[설명 사진] {br['file']} {scene.get(br['file'], '')}".rstrip()))
    rows.sort()
    with open(os.path.join(OUT, f"{cams.EP}_자막목록.srt"), "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(rows, 1):
            f.write(f"{i}\n{ts(a).replace('.', ',')} --> {ts(b).replace('.', ',')}\n{t}\n\n")
    # cut list: removed source ranges between kept islands
    isl = plan["islands"]
    cuts = []
    for a, b in zip(isl, isl[1:]):
        gap = b["src0"] - a["src1"]
        if gap > 0.8:
            cuts.append((a["t1"], a["src1"], b["src0"], gap))
    with open(os.path.join(OUT, f"{cams.EP}_컷목록.txt"), "w", encoding="utf-8") as f:
        f.write(f"완성 길이 {mmss(plan['lines'][-1]['t1'])} (엔딩 제외), 원본 사용 구간 {len(isl)}개\n")
        f.write("편집 지점(미리보기 시간) | 원본에서 뺀 구간(원장B 캠 기준 초) | 뺀 길이\n")
        for t, s0, s1, g in cuts:
            f.write(f"{mmss(t):>7} | {s0:7.1f} ~ {s1:7.1f} | {g:5.1f}초\n")
    print(len(rows), "srt rows,", len(cuts), "cuts > 0.8s")


if __name__ == "__main__":
    main()
