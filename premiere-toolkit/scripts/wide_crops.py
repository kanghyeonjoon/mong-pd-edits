"""Fit the DJI full-shot crop per WIDE segment (the DJI framing drifts).

For each WIDE camera segment: sample frames, find both people by their teal
scrubs and dark hair, then frame them as 기획안9 did: 175 %, centred, a little head room, upper body only. If a person is already cut at the source edge, fall back to
the asking speaker's one-shot. Writes analysis/wide_crops.json.
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cams  # noqa: E402
import render_preview as rp  # noqa: E402

W = os.path.dirname(HERE)
SW, SH = 480, 270  # analysis size


def grab(key, t_src):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t_src:.3f}", "-i",
                          os.path.join(cams.SRC, cams.FILES[key][0]), "-frames:v", "1",
                          "-vf", f"scale={SW}:{SH}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(SH, SW, 3).astype(int)


def people(img):
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    teal = (g - r > 45) & (b - r > 30) & (g > 90)
    cols = np.where(teal.sum(axis=0) >= 3)[0]
    if len(cols) < 10:
        return None
    x0, x1 = cols.min(), cols.max()
    rows = np.where(teal[:, x0:x1 + 1].sum(axis=1) >= 2)[0]
    t_top = rows.min()
    dark = (img.max(axis=2) < 75)
    top_skip = int(SH * 0.04)
    hr = np.where(dark[top_skip:t_top, x0:x1 + 1].sum(axis=1) >= 4)[0] + top_skip
    head = hr.min() if len(hr) else max(0, t_top - 60)
    # hair sits at most ~75 px (analysis scale) above the scrubs' top
    head = max(head, t_top - 75)
    return x0 / SW, x1 / SW, head / SH


UPPER_BODY_SCALE = 175.0   # 기획안9 UpperBodyV17: full shots at 175 %, trousers barely in frame
HEAD_ROOM = 0.12           # of the frame height above the highest head


def fit(ext):
    x0, x1, head = ext
    scale = UPPER_BODY_SCALE
    win_w = 1.0 / (scale / 100)
    win_h = win_w  # same fraction vertically (aspect preserved)
    cx = (x0 + x1) / 2
    cx = min(max(cx, win_w / 2), 1 - win_w / 2)
    top = max(0.0, head - HEAD_ROOM * win_h)
    cy = min(max(top + win_h / 2, win_h / 2), 1 - win_h / 2)
    s = scale / 100
    px = 0.5 - (cx - 0.5) * s
    py = 0.5 - (cy - 0.5) * s
    return round(scale, 1), round(px, 4), round(py, 4)


# questions the user wants on the asker's one-shot although the full shot is usable (by their bar text)
ONE_SHOT = []


def main():
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    segs = rp.camera_segments(plan, apply_crops=False)
    out = []
    for a, b, mode, _ in segs:
        if mode != "WIDE":
            continue
        exts = []
        for t in [a + 0.1 + (b - a - 0.2) * k / 4 for k in range(5)]:
            # each sample from the island it falls in (a shot can start a frame or two before its island)
            isl = next(i for i in plan["islands"] if i["t0"] - 1e-6 <= t <= i["t1"] + 1e-6)
            T = isl["src0"] + (t - isl["t0"])
            key, s = cams.source_for("WIDE", T)
            e = people(grab(key, s))
            if e:
                exts.append(e)
        rec = {"t0": round(a, 3), "t1": round(b, 3)}
        if not exts:
            rec["fallback"] = True
        else:
            x0 = min(e[0] for e in exts)
            x1 = max(e[1] for e in exts)
            head = min(e[2] for e in exts)
            rec["ext"] = [round(x0, 3), round(x1, 3), round(head, 3)]
            centers = [(e[0] + e[1]) / 2 for e in exts]
            rec["drift"] = round(max(centers) - min(centers), 3)
            heads = [e[2] for e in exts]
            rec["vdrift"] = round(max(heads) - min(heads), 3)
            if x0 < 0.02 or x1 > 0.98:
                rec["fallback"] = True
            elif rec["drift"] > 0.04 or rec["vdrift"] > 0.05:
                rec["fallback"] = True
                rec["moving"] = True
            else:
                rec["motion"] = fit((x0, x1, head))
        ln = max((x for x in plan["lines"] if x["t0"] - rp.LEAD <= a + 0.02), key=lambda x: x["t0"])
        rec["spk"] = ln["spk"]
        rec["what"] = (ln.get("bar") or ln.get("text") or ln["say"])[:24]
        if rec["what"] in ONE_SHOT:
            rec.pop("motion", None)
            rec["fallback"] = rec["user"] = True
        out.append(rec)
        print(rec)
    json.dump(out, open(os.path.join(W, "analysis", "wide_crops.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
