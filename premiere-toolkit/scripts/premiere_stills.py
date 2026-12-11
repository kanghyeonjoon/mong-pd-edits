"""Grab single frames from Premiere through its own exporter (a 1-frame render each; QE exportFramePNG can hang).

Usage: premiere_stills.py name:frame [name:frame ...]
Writes work/premiere_frames/<name>.png.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_premiere as rr  # noqa: E402
import run_premiere as rp  # noqa: E402

W = os.path.dirname(HERE)
OUT = os.path.join(W, "work", "premiere_frames")


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(W, "work", "pr_render"), exist_ok=True)   # Premiere's exporter does not make folders
    cfg = json.load(open(os.path.join(rp.P, "data", "step06_audio.json"), encoding="utf-8"))
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, "render_range.jsx"), encoding="utf-8").read()
    data = os.path.join(rp.P, "data", "render_range.json")
    for arg in sys.argv[1:]:
        name, f = arg.rsplit(":", 1)
        f = int(f)
        mp4 = os.path.join(W, "work", "pr_render", f"still_{name}.mp4")
        json.dump({"proj": cfg["proj"], "seq": cfg["seq"], "preset": rr.PRESET, "f0": f, "f1": f + 1, "out": mp4},
                  open(data, "w", encoding="utf-8"), ensure_ascii=False)
        rp.call(lib + "\n" + f'var D=loadJSON("{data}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();")
        png = os.path.join(OUT, name + ".png")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mp4, "-frames:v", "1", png], check=True)
        os.remove(mp4)
        print(png, flush=True)


if __name__ == "__main__":
    main()
