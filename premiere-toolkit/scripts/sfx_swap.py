"""Put the clean effects (make_sfx_clean.py) into the episode's Premiere project in place of the crackling ones.

Copies ~/클로드코드/client/SFX_clean/SHOW_SFX_*.wav next to the project (Assets/SFX, new names: the old files stay
as they are), saves the project and copies it to 편집/백업, then runs premiere/sfx_swap.jsx: every clip keeps its place,
length and level and plays the new sound.

Usage: python3 sfx_swap.py [census.json]   (another episode: its premiere/data/census.json gives the project and sequence;
       the external drive must be mounted and that project active in Premiere)
"""
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402

CLEAN = os.path.expanduser("~/클로드코드/client/SFX_clean")
MAP = {"SHOW_REF_list.wav": "SHOW_SFX_pop.wav", "SHOW_REF_pastel.wav": "SHOW_SFX_sparkle.wav",
       "SHOW_REF_transition.wav": "SHOW_SFX_whoosh.wav", "SHOW_REF_warning.wav": "SHOW_SFX_alert.wav",
       "SHOW_REF_brush.wav": "SHOW_SFX_brush.wav", "SHOW_REF_brush2.wav": "SHOW_SFX_brush2.wav",
       "SHOW_question.wav": "SHOW_SFX_question.wav", "SHOW_REF_accent.wav": None}


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(rp.P, "data", "census.json")
    cfg = json.load(open(src, encoding="utf-8"))
    cfg = {"proj": cfg["proj"], "seq": cfg["seq"]}
    sfx_dir = os.path.join(os.path.dirname(cfg["proj"]), "Assets", "SFX")
    if not os.path.isdir(sfx_dir):
        raise SystemExit(f"no {sfx_dir}: is the external drive mounted (as Untitled)?")
    pairs = []
    for old, new in MAP.items():
        if not new:
            continue
        dst = os.path.join(sfx_dir, new)
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(CLEAN, new), dst)
        pairs.append([os.path.join(sfx_dir, old), dst])
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    print(rp.call(lib + "\nvar P=" + json.dumps(cfg["proj"], ensure_ascii=False) + ";\n(function(){ if (!same(app.project.path, P))"
                  " throw Error('active project is ' + app.project.path); app.project.save(); return 'saved'; })();"))
    stem = os.path.splitext(os.path.basename(cfg["proj"]))[0]
    bak = os.path.join(os.path.dirname(cfg["proj"]), "백업", f"{stem}_효과음교체전_{datetime.date.today():%Y%m%d}.prproj")
    if not os.path.exists(bak):
        shutil.copy2(cfg["proj"], bak)
        print("backup", bak)
    body = open(os.path.join(rp.P, "sfx_swap.jsx"), encoding="utf-8").read()
    data = dict(cfg, map=pairs)
    print(rp.call(lib + "\nvar D=" + json.dumps(data, ensure_ascii=False) + ";var LO=0,HI=0;\n(function(){\n" + body + "\n})();"))


if __name__ == "__main__":
    main()
