"""Frame the DJI full shots wider so both doctors are whole (user 2026-10-31 on 11편: "풀샷이 이상한데 조금 더 원장님들이
보이게 풀샷 잡아줄래?"; 2026-11-01 "12편도 같은작업해줘").

The build cropped every full shot at 기획안9's 175 % around the teal scrubs (wide_crops.py). This shoot sits wider apart,
so 원장B's coat and hair fell off the left edge and 원장A's shoulder off the right. Here the CAM_WIDE clips on V2 are
read live (wide_read.jsx), SAMPLES frames of each shot are cut out with BiRefNet portrait (people only, not the chairs
or the table), and the union of the two people over the shot gives its window:
  - one scale for all full shots: the widest pair plus MARGIN of the source width on each side
  - centred on the pair, the higher head HEAD of the frame below the top
The spin-in keys of a question transition are scaled by the same factor, and kept large enough to cover the frame
while rotated.

Usage: thumb-venv python reframe_wide.py [--apply | --revert]
Without a flag it writes premiere/data/reframe_wide.json and work/wide_people/sheet.jpg (each sampled frame, the people
found and the new window). --apply saves the project, copies it to 편집/백업, and runs reframe_wide.jsx, which checks
the old values first. --revert puts the old values from reframe_wide.json back.
"""
import json
import math
import os
import shutil
import subprocess
import sys

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ro_state  # noqa: E402
import run_premiere as rp  # noqa: E402

MARGIN = 0.035   # of the source width, beyond each doctor's outer edge
HEAD = 0.08      # of the frame height above the higher head
SAMPLES = 5      # frames per shot (after a spin-in)
SPIN = 0.30      # seconds of a spin-in, not sampled
AW, AH = 960, 540
OUT = os.path.join(W, "work", "wide_people")
DATA = os.path.join(rp.P, "data", "reframe_wide.json")
BACKUP = "클라이언트12_4기말기_편집_풀샷수정전_20261101.prproj"


def run(step, data, timeout=600):
    path = os.path.join(rp.P, "data", step + ".json")
    if data is not None:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, step + ".jsx"), encoding="utf-8").read()
    return rp.call(lib + "\n" + f'var D=loadJSON("{path}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();", timeout)


class Cutout:
    def __init__(self):
        so = ort.SessionOptions()
        so.intra_op_num_threads = 8
        # CPU: rembg's CoreML pick stalls on this model
        self.sess = ort.InferenceSession(os.path.expanduser("~/.u2net/birefnet-portrait.onnx"), so, providers=["CPUExecutionProvider"])
        self.inp = self.sess.get_inputs()[0].name

    def people(self, img):
        """(left, right, head top) of everyone in the frame, as fractions of the frame, and the mask."""
        mean, std = np.array([0.485, 0.456, 0.406]), np.array([0.229, 0.224, 0.225])
        x = np.asarray(img.resize((1024, 1024), Image.LANCZOS)).astype(np.float64)
        x = ((x / max(x.max(), 1e-6) - mean) / std).transpose(2, 0, 1)[None].astype(np.float32)
        pred = 1 / (1 + np.exp(-self.sess.run(None, {self.inp: x})[0][0, 0]))
        pred = (pred - pred.min()) / (pred.max() - pred.min())
        m = np.asarray(Image.fromarray((pred * 255).astype(np.uint8)).resize((AW, AH), Image.LANCZOS)) > 127
        n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)
        keep = np.zeros_like(m)
        for k in range(1, n):
            if st[k, cv2.CC_STAT_AREA] >= 0.004 * AW * AH:   # a person, not a stray patch of cup or table
                keep |= lab == k
        cols = np.where(keep.sum(axis=0) >= 3)[0]
        rows = np.where(keep.sum(axis=1) >= 3)[0]
        return (cols.min() / AW, (cols.max() + 1) / AW, rows.min() / AH), keep


def grab(path, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1", "-vf", f"scale={AW}:{AH}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return Image.frombytes("RGB", (AW, AH), raw)


def shots(clips):
    """Full-shot clips that follow each other on the timeline from one file are one shot."""
    out = []
    for c in sorted(clips, key=lambda c: c["a"]):
        if out and out[-1][-1]["b"] == c["a"] and out[-1][-1]["path"] == c["path"]:
            out[-1].append(c)
        else:
            out.append([c])
    return out


def source_time(shot, f):
    c = next(c for c in shot if c["a"] <= f < c["b"])
    return c["inS"] + (f - c["a"]) / 25


def min_cover(pos, deg):
    """Smallest scale (1 = 100 %) at which the frame is covered by the 16:9 source placed at pos and turned by deg."""
    px, py = pos[0] * 1920, pos[1] * 1080
    need = 0
    for sign in (1, -1):   # either way round
        th = math.radians(deg) * sign
        for cx, cy in ((0, 0), (1920, 0), (0, 1080), (1920, 1080)):
            vx, vy = cx - px, cy - py
            u = vx * math.cos(th) + vy * math.sin(th)
            v = -vx * math.sin(th) + vy * math.cos(th)
            need = max(need, abs(u) / 960, abs(v) / 540)
    return need


def plan():
    clips = ro_state.ro_call(open(os.path.join(rp.P, "wide_read.jsx"), encoding="utf-8").read(), rp_cfg())   # read only
    cut = Cutout()
    os.makedirs(OUT, exist_ok=True)
    found = []
    for sh in shots(clips):
        a, b = sh[0]["a"], sh[-1]["b"]
        lead = round(SPIN * 25) if sh[0]["rkeys"] else 2
        fs = [round(a + lead + (b - 2 - a - lead) * k / (SAMPLES - 1)) for k in range(SAMPLES)]
        ext, pics = [], []
        for f in fs:
            img = grab(sh[0]["path"], source_time(sh, f))
            e, m = cut.people(img)
            ext.append(e)
            pics.append((f, img, m, e))
        L, R, top = min(e[0] for e in ext), max(e[1] for e in ext), min(e[2] for e in ext)
        found.append({"shot": sh, "L": L, "R": R, "top": top, "pics": pics})
        print(f"{sh[0]['name']} {a}-{b}: people {L:.3f}-{R:.3f}, head {top:.3f} (frames {fs})", flush=True)
    S = math.floor(100 / max(f["R"] - f["L"] + 2 * MARGIN for f in found))
    w = 100 / S
    rows, sheet = [], []
    for f in found:
        cx = min(max((f["L"] + f["R"]) / 2, w / 2), 1 - w / 2)
        cy = min(max(f["top"] - HEAD * w + w / 2, w / 2), 1 - w / 2)
        pos = [round(0.5 - (cx - 0.5) * S / 100, 4), round(0.5 - (cy - 0.5) * S / 100, 4)]
        f["win"] = (cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2)
        for c in f["shot"]:
            new = {"pos": pos, "scale": S, "skeys": []}
            if c["skeys"]:
                k0 = c["skeys"][-1][1]   # the steady scale the spin-in lands on
                rot = dict((round(t, 3), v) for t, v in c["rkeys"])
                for t, v in c["skeys"]:
                    need = min_cover(pos, rot.get(round(t, 3), 0)) * 100
                    new["skeys"].append([t, round(max(v * S / k0, need + 0.5 if need > S else S), 3)])
            rows.append({"name": c["name"], "inS": c["inS"], "a": c["a"],
                         "old": {"pos": c["pos"], "scale": c["scale"], "skeys": c["skeys"]}, "new": new})
            print(f"  {c['name']}: scale {c['scale']} -> {S}, position {c['pos']} -> {pos}"
                  + (f", spin-in keys {[k[1] for k in new['skeys']]}" if new["skeys"] else ""))
        sheet.append(f)
    json.dump({**rp_cfg(), "rows": rows, "scale": S, "margin": MARGIN, "head": HEAD}, open(DATA, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    draw_sheet(sheet)


def draw_sheet(found):
    tw, th = 480, 270
    img = Image.new("RGB", (tw * SAMPLES + 4 * (SAMPLES - 1), (th + 4) * len(found)), "white")
    for i, f in enumerate(found):
        for j, (fr, pic, m, e) in enumerate(f["pics"]):
            a = np.asarray(pic).astype(float)
            a = (a * (0.45 + 0.55 * m[..., None])).astype(np.uint8)
            t = Image.fromarray(a).resize((tw, th))
            d = ImageDraw.Draw(t)
            d.rectangle([e[0] * tw, e[2] * th, e[1] * tw, th - 1], outline=(0, 160, 255), width=1)
            x0, y0, x1, y1 = f["win"]
            d.rectangle([x0 * tw, y0 * th, x1 * tw - 1, y1 * th - 1], outline=(255, 40, 40), width=2)
            d.text((4, 4), f"{f['shot'][0]['name']} f{fr}", fill=(255, 255, 0))
            img.paste(t, (j * (tw + 4), i * (th + 4)))
    img.save(os.path.join(OUT, "sheet.jpg"), quality=88)


def rp_cfg():
    cfg = json.load(open(os.path.join(rp.P, "data", "census.json"), encoding="utf-8"))
    return {"proj": cfg["proj"], "seq": cfg["seq"]}


def apply(revert=False):
    data = json.load(open(DATA, encoding="utf-8"))
    if revert:
        for r in data["rows"]:
            r["old"], r["new"] = r["new"], r["old"]
    else:
        print(rp.call('app.project.save(); "saved"'))
        dst = os.path.join(os.path.dirname(data["proj"]), "백업", BACKUP)
        if not os.path.exists(dst):
            shutil.copy2(data["proj"], dst)
            print("backup", dst)
    print(run("reframe_wide", data))


if __name__ == "__main__":
    if "--apply" in sys.argv or "--revert" in sys.argv:
        apply("--revert" in sys.argv)
    else:
        plan()
