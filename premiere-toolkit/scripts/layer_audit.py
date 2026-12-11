"""Caption layers that should come and go together, checked on the live timeline (read only; work/census.json from
ro_state.py or face_sync.py). Reported frame ranges:
  - an emphasis (V17) over a caption bar or a question bar (V5): two captions at once (사용자 2026-11-01 on 11편 9:55.20,
    "다음 진료까지 기다리지 마세요" over the question "병원에 꼭 말씀드려야 할 때는요?": "이거 수정해줘")
  - a dialogue line (V8), a name (V6) or a role (V7) with no caption bar under it, or a bar with no name, role or line
  - a Q mark (V9) or question words (V10) without the question bar, or the bar without them
  - a tag (V18) without an emphasis; panel words (V11~V16) without a panel (V4)
Usage: layer_audit.py
"""
import json
import os

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tc(f):
    return f"{f // 1500}:{f % 1500 / 25:05.2f}"


def cover(n, clips, pick=lambda c: True):
    a = [False] * n
    for c in clips:
        if pick(c):
            for x in range(max(0, c[1]), min(n, c[2])):
                a[x] = True
    return a


def runs(flags):
    out, x, n = [], 0, len(flags)
    while x < n:
        if not flags[x]:
            x += 1
            continue
        y = x
        while y < n and flags[y]:
            y += 1
        out.append((x, y))
        x = y
    return out


def audit(cen):
    v = cen["v"]
    n = max(c[2] for t in v for c in t)
    bar = cover(n, v[4], lambda c: c[0].startswith("BAR_"))
    qbar = cover(n, v[4], lambda c: c[0].startswith("QBAR"))
    name, role, line = cover(n, v[5]), cover(n, v[6]), cover(n, v[7])
    q, qtxt, emph, tag, panel = cover(n, v[8]), cover(n, v[9]), cover(n, v[16]), cover(n, v[17]), cover(n, v[3])
    ptxt = [any(cover(n, v[t])[x] for t in range(10, 16)) for x in range(n)] if False else None
    checks = {
        "emphasis over a caption bar": [emph[x] and bar[x] for x in range(n)],
        "emphasis over a question bar": [emph[x] and qbar[x] for x in range(n)],
        "line, name or role without a bar": [(line[x] or name[x] or role[x]) and not bar[x] for x in range(n)],
        "bar without its name, role or line": [bar[x] and not (name[x] and role[x] and line[x]) for x in range(n)],
        "Q mark or words without the question bar": [(q[x] or qtxt[x]) and not qbar[x] for x in range(n)],
        "question bar without Q mark or words": [qbar[x] and not (q[x] and qtxt[x]) for x in range(n)],
        "tag without an emphasis": [tag[x] and not emph[x] for x in range(n)],
    }
    pt = [False] * n
    for t in range(10, 16):
        for c in v[t]:
            for x in range(max(0, c[1]), min(n, c[2])):
                pt[x] = True
    checks["panel words without a panel"] = [pt[x] and not panel[x] for x in range(n)]
    return {k: runs(f) for k, f in checks.items()}


def main():
    cen = json.load(open(os.path.join(W, "work", "census.json"), encoding="utf-8"))
    for k, rs in audit(cen).items():
        print(f"{k}: {len(rs)}" + "".join(f"\n   {tc(a)} {a}-{b} ({b - a} f)" for a, b in rs[:20]))


if __name__ == "__main__":
    main()
