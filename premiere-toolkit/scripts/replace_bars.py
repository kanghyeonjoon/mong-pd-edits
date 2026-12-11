"""Put the solid v2 caption bars (make_bar_mogrt.py SOLID: denser fill, soft shadow) on V5 of the live timeline,
keeping hand edits (2026-10-31 caption polish; made from 기획안10's replace_bars.py).

Usage: replace_bars.py [--apply] [--resume] [--v1]   (--v1: back to the first bars, SHOW_Bar_F/M.mogrt)
Reads V5 as it is now (census). BAR_F_* / BAR_M_* clips (each piece a razor left) become the bar template with the
same name and frames; QBAR_* question bars stay PNGs and are put back with their 기획안9 slide-in (step04 keys, first
piece only). Without --apply it prints the plan.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402


def run(path):
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, "replace_bars.jsx"), encoding="utf-8").read()
    print(rp.call(lib + "\n" + f'var D=loadJSON("{path}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();", 1200))


def main():
    path = os.path.join(rp.P, "data", "replace_bars.json")
    if "--resume" in sys.argv:   # after a stop half way: the plan made from V5 before it was cleared
        data = json.load(open(path, encoding="utf-8"))
        data["resume"] = True
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        return run(path)
    import ro_state
    ro_state.main()   # read only
    v5 = json.load(open(os.path.join(W, "work", "census.json"), encoding="utf-8"))["v"][4]
    stills = {r["name"]: r for r in json.load(open(os.path.join(rp.P, "data", "step04_stills.json"), encoding="utf-8"))["rows"]}
    clips, seen = [], set()
    for name, f0, f1 in v5:
        if name.startswith("BAR_"):
            clips.append({"name": name, "f0": f0, "f1": f1, "kind": "bar", "spk": name.split("_")[1]})
        elif name.startswith("QBAR_"):
            row = {"name": name, "f0": f0, "f1": f1, "kind": "qbar", "png": stills[name]["png"]}
            if name not in seen and stills[name].get("anim"):   # the slide-in on the question bar's first piece only
                row["anim"] = stills[name]["anim"]
            seen.add(name)
            clips.append(row)
        else:
            raise SystemExit(f"unexpected clip on V5: {name} {f0}-{f1}")
    if any(c["kind"] == "bar" and c["spk"] not in ("F", "M") for c in clips):
        raise SystemExit("a bar without a speaker in its name")
    print(f"V5: {sum(c['kind'] == 'bar' for c in clips)} bar pieces "
          f"(F {sum(c.get('spk') == 'F' for c in clips)}, M {sum(c.get('spk') == 'M' for c in clips)}), "
          f"{sum(c['kind'] == 'qbar' for c in clips)} question bar pieces")
    if "--apply" in sys.argv:
        cfg = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
        tdir = os.path.join(os.path.dirname(cfg["proj"]), "Templates")
        suffix = "" if "--v1" in sys.argv else "_v2"
        data = {"proj": cfg["proj"], "seq": cfg["seq"], "resume": False,
                "tpl": {spk: os.path.join(tdir, f"SHOW_Bar_{spk}{suffix}.mogrt") for spk in ("F", "M")}, "clips": clips}
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        run(path)


if __name__ == "__main__":
    main()
