"""Match each one-shot camera's Lumetri exposure to the preview's wall brightness, through Premiere's own exporter.

Usage: calibrate_lumetri.py   (after premiere_build.py: the cameras and their Lumetri are on the timeline)
The preview grades the 1S7A camera with a curve (cams.GRADE) and leaves the A cam as shot; the Premiere build uses
기획안9's Lumetri (as 기획안10) instead, whose exposure is set here per camera file. For the F and the M one-shot it
takes the longest one-shot clip with no photo, panel or full shot over it, renders its middle frame with a few exposure
values (1-frame exports; QE exportFramePNG can hang Premiere), measures a stretch of plain wall above the captions
and finds the exposure that gives the preview's level there (secant steps). Only that clip's Lumetri is touched.
Writes analysis/lumetri_exposure.json; then build_premiere.py and run_premiere.py lumetri apply it to every one-shot.
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cams  # noqa: E402
import render_premiere as rr  # noqa: E402
import run_premiere as rp  # noqa: E402

W = os.path.dirname(HERE)
DATA = os.path.join(W, "premiere", "data")
OUT = os.path.join(W, "work", "lumetri_cal")
REG = {"F": (150, 80, 650, 450), "M": (100, 80, 450, 400)}   # plain wall in the one-shot frame: x0, y0, x1, y1


def load(step):
    return json.load(open(os.path.join(DATA, step + ".json"), encoding="utf-8"))


def frame_rgb(path, f=None):
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", f"{f / 25 + 0.001:.3f}"] if f is not None else []) + \
          ["-i", path, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3).astype(float)


def preview_frame(f, spk):
    """The preview's frame f: from the full preview if there is one, else from a 2-second preview render around it
    (15·16편 had no full preview: the voice came from Adobe after the plan)."""
    full = os.path.join(W, "preview", f"{cams.EP}_미리보기_v1.mp4")   # 17편
    if os.path.exists(full):
        return frame_rgb(full, f)
    f0 = max(0, f - 25)
    seg = os.path.join(OUT, f"preview_{spk}_{f}.mp4")
    if not os.path.exists(seg):
        subprocess.run([sys.executable, os.path.join(HERE, "render_preview.py"), "--start", f"{f0 / 25:.3f}",
                        "--end", f"{(f + 25) / 25:.3f}", "--out", seg], check=True, capture_output=True)
    return frame_rgb(seg, f - f0)


def wall(a, spk):
    x0, y0, x1, y1 = REG[spk]
    r = a[y0:y1, x0:x1]
    return float((0.2126 * r[..., 0] + 0.7152 * r[..., 1] + 0.0722 * r[..., 2]).mean())


def jsx(name, data):
    path = os.path.join(DATA, f"{name}_cal.json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, name + ".jsx"), encoding="utf-8").read()
    return rp.call(lib + "\n" + f'var D=loadJSON("{path}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();")


def main():
    os.makedirs(OUT, exist_ok=True)
    cam_rows = load("step02_cameras")["rows"]
    lum = load("lumetri")
    proj, seq = lum["proj"], lum["seq"]
    cover = [(r["f0"], r["f0"] + r["n"]) for r in load("step04_stills")["rows"] if r["tr"] in (2, 3)]
    over = [(r["f0"], r["f0"] + r["n"]) for r in cam_rows if r["tr"] == 1]
    preview = os.path.join(W, "preview", f"{cams.EP}_미리보기_v1.mp4")   # 17편: the preview of this plan
    path = os.path.join(W, "analysis", "lumetri_exposure.json")
    result = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    # 17편: every camera file on its own (1S7A0750 after the break is graded 150 -> 194 in the preview, its own exposure)
    keys = [k for k in cams.FILES if any(r["tr"] == 0 and r["src"][:-3] == k for r in cam_rows)]
    for key in keys:
        spk = "F" if key in cams.CAMS["F"] else "M"
        r = max((r for r in cam_rows if r["tr"] == 0 and r["src"][:-3] == key and r["name"].startswith(f"CAM_{spk}_")
                 and not r["name"].endswith("u")
                 and not any(a < r["f0"] + r["n"] and b > r["f0"] for a, b in cover + over)), key=lambda r: r["n"])
        f = r["f0"] + r["n"] // 2
        fname = cams.FILES[key][0]
        values = dict(lum["cams"][fname])
        target = wall(preview_frame(f, spk), spk)
        tried = []

        def measure(e):
            jsx("lumetri", {"proj": proj, "seq": seq, "cams": {fname: dict(values, **{"19": round(e, 3)})}, "only": [r["name"]]})
            mp4 = os.path.join(OUT, f"{spk}_{e:.3f}.mp4")
            jsx("render_range", {"proj": proj, "seq": seq, "preset": rr.PRESET, "f0": f, "f1": f + 1, "out": mp4})
            lv = wall(frame_rgb(mp4), spk)
            tried.append((round(e, 3), round(lv, 1)))
            print(f"{spk} {r['name']} frame {f}: exposure {e:.3f} -> wall {lv:.1f} (preview {target:.1f})", flush=True)
            return lv
        e0 = float(values["19"])
        l0 = measure(e0)
        e1 = e0 + (0.3 if l0 < target else -0.3)
        l1 = measure(e1)
        for _ in range(4):
            if abs(l1 - target) < 0.8 or l1 == l0:
                break
            e0, l0, e1 = e1, l1, e1 + (target - l1) * (e1 - e0) / (l1 - l0)
            l1 = measure(e1)
        result[key] = round(e1, 3)
        print(f"{spk}: {key} exposure {e1:.3f}, wall {l1:.1f} vs preview {target:.1f}; tried {tried}", flush=True)
    json.dump(result, open(path, "w", encoding="utf-8"), indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main()
