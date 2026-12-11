"""Dialogue captions that are only "네" (사용자 2026-11-01 on 11편 2:34.92, bar "원장A | 네": "이렇게 네 하나만
있는데 그다음 문장에 넣어서 만들어줘, 네, 이런식으로", then on seeing nothing follows there "네 만 나오는경우라 자막바를
그냥 없애줘"):
  - a speaker unit (V5 bar, V6 name, V7 role, V8 lines) holding nothing but "네" goes, every piece of it, and the screen
    has no caption while it is said (what follows is on a panel or an emphasis caption);
  - a "네" followed in the same unit by the next line becomes part of that line, "네, <line>", shown from the "네" on:
    the first "네" piece runs on to the end of that line and takes its text, the other pieces go.
Read from the live timeline (ro_state.py), so it works whether the episode's project is the active one or only open.
Usage: ne_captions.py [--apply]
Without --apply it prints the plan (premiere/data/ne_captions.json). --apply saves that project, copies it to 편집/백업
and runs ne_captions.jsx, which checks every clip first and changes nothing if one is not where the plan saw it. Only
the active project gets written to disk: for a project that is only open the copy is its last save and the change stays
in Premiere until that project is made active and saved (activate.py).
"""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ro_state  # noqa: E402
import run_premiere as rp  # noqa: E402

STAMP = "네자막전_20261101"
DATA = os.path.join(rp.P, "data", "ne_captions.json")
PUNCT = re.compile(r"[\s.,!?…~]")


def only_ne(t):
    core = PUNCT.sub("", t or "")
    return bool(core) and set(core) <= {"네"}


def tc(f):
    return f"{f // 1500}:{f % 1500 / 25:05.2f}"


def plan(rows):
    v8 = sorted((r for r in rows if r["tr"] == 7), key=lambda r: r["f0"])
    ops, skip, i = [], [], 0
    while i < len(v8):
        if not only_ne(v8[i].get("t")):
            i += 1
            continue
        j = i   # the pieces of one "네" (a pause cut splits a clip in two)
        while j + 1 < len(v8) and only_ne(v8[j + 1].get("t")) and v8[j + 1]["f0"] == v8[j]["f1"]:
            j += 1
        ne, nxt = v8[i:j + 1], v8[j + 1] if j + 1 < len(v8) else None
        a, b = ne[0]["f0"], ne[-1]["f1"]
        bars = [r for r in rows if r["tr"] == 4 and r["f0"] < b and r["f1"] > a]
        lo, hi = min(r["f0"] for r in bars), max(r["f1"] for r in bars)
        inner = [r for r in v8 if r["f0"] < hi and r["f1"] > lo]
        if lo == a and hi == b and all(only_ne(r.get("t")) for r in inner):
            unit = [r for r in rows if r["tr"] in (4, 5, 6, 7) and r["f0"] >= a and r["f1"] <= b]
            ops.append({"kind": "remove", "a": a, "b": b, "remove": [[r["tr"], r["name"], r["f0"], r["f1"]] for r in unit]})
        elif nxt and nxt["f0"] == b and nxt["f1"] <= hi and not (nxt.get("acc") or ""):
            ops.append({"kind": "merge", "a": a, "b": b, "keep": [7, ne[0]["name"], ne[0]["f0"], ne[0]["f1"]],
                        "remove": [[7, r["name"], r["f0"], r["f1"]] for r in ne[1:] + [nxt]],
                        "end": nxt["f1"], "t": "네, " + nxt["t"]})
        else:
            skip.append(f"{tc(a)} {ne[0]['name']}: 네 in a unit {lo}-{hi} with no line right after it")
        i = j + 1
    return ops, skip


def main():
    ro_state.main()   # census and captions as they are now (read only)
    cfg = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
    rows = json.load(open(os.path.join(W, "work", "caption_live.json"), encoding="utf-8"))
    ops, skip = plan(rows)
    for op in ops:
        what = f"'{op['t']}' {op['a']}-{op['end']}" if op["kind"] == "merge" else f"{len(op['remove'])} clips"
        print(f"{op['kind']} {tc(op['a'])}-{tc(op['b'])}: {what}; out " + ", ".join(f"V{c[0] + 1} {c[1]} {c[2]}-{c[3]}" for c in op["remove"]))
    for s in skip:
        print("skip", s)
    data = {"proj": cfg["proj"], "seq": cfg["seq"], "ops": ops}
    json.dump(data, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if "--apply" in sys.argv and ops:
        print(ro_state.ro_call("var s = guard(D); for (var i = 0; i < app.projects.numProjects; i++) "
                               "if (same(app.projects[i].path, D.proj)) app.projects[i].save(); return 'saved';", data))
        name = os.path.splitext(os.path.basename(cfg["proj"]))[0] + "_" + STAMP + ".prproj"
        dst = os.path.join(os.path.dirname(cfg["proj"]), "백업", name)
        if not os.path.exists(dst):
            shutil.copy2(cfg["proj"], dst)
            print("backup", dst)
        print(ro_state.ro_call(open(os.path.join(rp.P, "ne_captions.jsx"), encoding="utf-8").read(), data))


if __name__ == "__main__":
    main()
