"""Render a reviewable preview MP4 of the edit plan with ffmpeg.

Usage: render_preview.py [--start S] [--end E] [--out file.mp4] [--height 1080]
Times are output (edited) seconds. Requires numpy (asr venv).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cams  # noqa: E402
import spec  # noqa: E402
import fonts  # noqa: E402

W = os.path.dirname(HERE)
REPO = "/Users/me/클로드코드/client/scripts-repo/editing-history/ep9-20261015/project/Assets"
# clean 48 kHz effects (make_sfx_clean.py, 2026-11-11): the reference ones crackled ("효과음 마다 다 그래서")
SFX_CLEAN = os.path.expanduser("~/클로드코드/client/SFX_clean")
WORK = os.path.join(W, "work", "preview")
FPS = 25
SR = 48000
LEAD = 0.15
END_THANKS = 2.0
END_LOGO = 3.5

# ---------------------------------------------------------------- styles
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
YELLOW_ACC = (255, 231, 60)
PASTEL_G, PASTEL_P = (174, 231, 160), (255, 174, 200)
DARK_G = (24, 99, 72)
TAG_BOX = (246, 242, 180)


def ass_col(rgb, a=0):
    r, g, b = rgb
    return "&H%02X%02X%02X%02X" % (a, b, g, r)


def esc(t):
    return t.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def ts(t):
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return "%d:%02d:%05.2f" % (h, m, s)


# ---------------------------------------------------------------- image io
def load_png(path):
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                    "stream=width,height", "-of", "csv=p=0", path],
                                   capture_output=True, text=True, check=True).stdout.strip().split(","))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 4).copy()


def save_png(arr, path):
    h, w = arr.shape[:2]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}",
                    "-i", "-", path], input=arr.tobytes(), check=True)


# ---------------------------------------------------------------- graphics
def make_qbar(text, out):
    """Question bar PNG fitted to text. Returns (text_cx, cy, q_cx)."""
    base = load_png(os.path.join(REPO, "StyleV2", "question_v3_80.png"))
    a = base[..., 3] > 200
    rgb = base[..., :3].astype(int)
    yel = a & (rgb[..., 0] > 200) & (rgb[..., 1] > 200) & (rgb[..., 2] < 170)
    grn = a & (rgb[..., 1] < 120) & (rgb[..., 0] < 90) & (rgb[..., 2] < 90)
    colsum = grn.sum(axis=0)
    gcols = np.where(colsum > colsum.max() * 0.5)[0]
    gx0, gx1 = gcols.min(), gcols.max() + 1
    ys, xs = np.where(grn[:, gx0:gx1])
    qy, qx = np.where(yel)
    q_cx = (qx.min() + qx.max()) / 2
    cy = (ys.min() + ys.max()) / 2
    tw = fonts.width(text, "Paperlogy-9Black", 93) + 4  # 기획안9 질문바: Paperlogy 186 x 50%
    need = int(tw + 160)
    nx1 = gx0 + need
    E = 90
    h, w = base.shape[:2]
    wide = np.zeros((h, max(w, nx1 + 10), 4), np.uint8)  # long questions run past the frame before centring
    wide[:, :gx0] = base[:, :gx0]
    body = base[:, gx0:gx1 - E]
    pos = gx0
    while pos < nx1 - E:
        n = min(body.shape[1], nx1 - E - pos)
        wide[:, pos:pos + n] = body[:, :n]
        pos += n
    wide[:, nx1 - E:nx1] = base[:, gx1 - E:gx1]
    # centre the whole bar (Q square + body) on the frame
    cols = np.where((wide[..., 3] > 0).any(axis=0))[0]
    dx = int(round(w / 2 - (cols.min() + cols.max()) / 2))
    out_arr = np.zeros_like(base)
    src0, dst0 = max(0, -dx), max(0, dx)
    n = min(wide.shape[1] - src0, w - dst0)
    out_arr[:, dst0:dst0 + n] = wide[:, src0:src0 + n]
    save_png(out_arr, out)
    return (gx0 + nx1) / 2 - 10 + dx, cy, q_cx + dx


def panel_side(p):
    """Where a panel's paper goes: on the left when its window shows the DJI side shot, so she faces it (she looks
    to the left of that frame; user 2026-11-08 on 13편's first panel), else on the right."""
    return "L" if p.get("pip") == "W" else "R"


def make_panel(title, out, side="R"):
    """Panel PNG with the green title box fitted to the title. Returns (cx, cy). side "L": the same, mirrored."""
    base = load_png(os.path.join(REPO, "StyleV2", "panel_v2_47.png"))
    rgb = base[..., :3].astype(int)
    c = rgb[176, 1398]
    box = (np.abs(rgb - c).sum(axis=2) < 40) & (base[..., 3] > 200)
    ys, xs = np.where(box)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    arr = base.copy()
    arr[y0 - 2:y1 + 2, x0 - 2:x1 + 2] = base[y0 + 198:y1 + 202, x0 - 2:x1 + 2]
    tw = fonts.width(title, "SBAggroB", 66)
    half = int(tw / 2 + 34)
    arr[y0:y1, int(cx) - half:int(cx) + half, :3] = c
    arr[y0:y1, int(cx) - half:int(cx) + half, 3] = 255
    if side == "L":   # lined paper and a centred box: a mirror is the same panel on the other side
        arr = arr[:, ::-1].copy()
        cx = arr.shape[1] - cx
    save_png(arr, out)
    return cx, cy


# ---------------------------------------------------------------- timeline
SOLO_ORDER = ["F", "WIDE", "F", "F2"]   # 13편: front, side, front, front pushed in, ...
SOLO_MIN_SHOT = 3.5                     # an angle changes at a source cut (hiding the jump) once it has run this long
SOLO_MAX_SHOT = 14.0                    # and at a sentence start once it has run this long without a cut
SOLO_EDGE_SHOT = 2.5                    # shortest shot right before or after a panel or question


def solo_segments(plan):
    """One speaker and three framings (spec.SOLO, 13편). The angle changes only where the source jumps (an island
    start), so the jump cut is hidden, and once a shot has run SOLO_MIN_SHOT; a shot longer than SOLO_MAX_SHOT changes
    at the next sentence start (the cameras are in sync there, so it is a plain multicam cut). A question (the PD off
    camera) shows her own wide framing; a panel's window shows the Canon, or the DJI where the spec says pip "W"."""
    lines, dur = plan["lines"], plan["duration"]
    points = sorted([(isl["t0"], 0) for isl in plan["islands"][1:]] + [(ln["t0"] - LEAD, 1) for ln in lines[1:]])
    segs, start, k = [], 0.0, 0
    for t, kind in points:
        if t - start >= (SOLO_MIN_SHOT if kind == 0 else SOLO_MAX_SHOT):
            segs.append([start, t, SOLO_ORDER[k % len(SOLO_ORDER)]])
            start, k = t, k + 1
    segs.append([start, dur, SOLO_ORDER[k % len(SOLO_ORDER)]])

    def overlay(segs, a, b, mode):
        out = []
        for s in segs:
            if s[1] <= a or s[0] >= b:
                out.append(s)
                continue
            if s[0] < a:
                out.append([s[0], a, s[2]])
            if s[1] > b:
                out.append([b, s[1], s[2]])
        out.append([a, b, mode])
        return sorted(out)
    for i, ln in enumerate(lines):
        if ln["k"] == "Q":
            nxt = lines[i + 1]["t0"] - LEAD if i + 1 < len(lines) else dur
            segs = overlay(segs, max(0.0, ln["t0"] - LEAD), nxt, "FW")
    for p in plan["panels"]:
        segs = overlay(segs, p["t0"] - LEAD, p["t1"], "PIP_" + p.get("pip", "F"))
    merged = []
    for s in segs:
        if s[1] - s[0] <= 1e-6:
            continue
        if merged and merged[-1][2] == s[2]:
            merged[-1][1] = s[1]
        elif (merged and s[1] - s[0] < 0.7 and not s[2].startswith("PIP_") and s[2] != "FW"
              and not merged[-1][2].startswith("PIP_") and merged[-1][2] != "FW"):
            merged[-1][1] = s[1]   # a sliver of a new angle goes to the shot before it (next to a panel: below)
        else:
            merged.append(list(s))
    # no short middle shot next to a panel or question (레퍼런스 채널): one under SOLO_EDGE_SHOT joins the shot on its
    # other side (a jump cut inside a shot is less of a blink than a flash of another angle)
    overlay_mode = lambda m: m.startswith("PIP_") or m == "FW"
    changed = True
    while changed:
        changed = False
        for i, s in enumerate(merged):
            if overlay_mode(s[2]) or s[1] - s[0] >= SOLO_EDGE_SHOT:
                continue
            nxt = merged[i + 1] if i + 1 < len(merged) else None
            prv = merged[i - 1] if i else None
            if nxt and overlay_mode(nxt[2]) and prv and not overlay_mode(prv[2]):
                prv[1] = s[1]
            elif prv and overlay_mode(prv[2]) and nxt and not overlay_mode(nxt[2]):
                nxt[0] = s[0]
            else:
                continue
            del merged[i]
            changed = True
            break
    return [s + [None] for s in merged]


# 15·16편 (spec.NODJI): two speakers, each on her or his own camera, no full shot ("dji 빼고", 2026-11-15)
DUO_ORDER = {"M": ["M", "M2", "M", "MW"], "F": ["F", "F2", "F", "FW"]}


def duo_segments(plan):
    """A speaker's stretch shows her or his one-shot. Inside a stretch the framing changes (base, pushed in, base,
    wide) only where the source jumps (an island start: the jump cut is hidden) once a shot has run SOLO_MIN_SHOT, or
    at a sentence start after SOLO_MAX_SHOT, and never with less than SOLO_EDGE_SHOT of the stretch left. A question
    shows the asker at her or his wide framing; a panel's window shows whoever speaks."""
    lines, dur = plan["lines"], plan["duration"]
    runs = []
    for i, ln in enumerate(lines):
        a = ln["t0"] - LEAD if i else 0.0
        b = lines[i + 1]["t0"] - LEAD if i + 1 < len(lines) else dur
        q = ln["k"] in ("Q", "W")
        if runs and runs[-1][2] == ln["spk"] and runs[-1][3] == q:
            runs[-1][1] = b
        else:
            runs.append([max(0.0, a), b, ln["spk"], q])
    isl_starts = [isl["t0"] for isl in plan["islands"][1:]]
    line_starts = [ln["t0"] - LEAD for ln in lines[1:]]
    segs = []
    for a, b, spk, q in runs:
        if q:
            segs.append([a, b, spk + "W"])
            continue
        order = DUO_ORDER[spk]
        pts = sorted([(t, 0) for t in isl_starts if a + 1e-6 < t < b - 1e-6] +
                     [(t, 1) for t in line_starts if a + 1e-6 < t < b - 1e-6])
        start, k = a, 0
        for t, kind in pts:
            if t - start >= (SOLO_MIN_SHOT if kind == 0 else SOLO_MAX_SHOT) and b - t >= SOLO_EDGE_SHOT:
                segs.append([start, t, order[k % len(order)]])
                start, k = t, k + 1
        segs.append([start, b, order[k % len(order)]])
    for p in plan["panels"]:
        a, b = p["t0"] - LEAD, p["t1"]
        out = []
        for s in segs:
            if s[1] <= a or s[0] >= b:
                out.append(s)
                continue
            if s[0] < a:
                out.append([s[0], a, s[2]])
            if s[1] > b:
                out.append([b, s[1], s[2]])
            out.append([max(s[0], a), min(s[1], b), "PIP_" + s[2][-1 if s[2].startswith("PIP_") else 0]])
        segs = sorted(out)
    merged = []
    for s in segs:
        if s[1] - s[0] <= 1e-6:
            continue
        if merged and merged[-1][2] == s[2]:
            merged[-1][1] = s[1]
        elif merged and s[1] - s[0] < 0.7 and s[2][0] == merged[-1][2][0] and not s[2].startswith("PIP_"):
            merged[-1][1] = s[1]   # a sliver of another framing of the same speaker goes to the shot before it
        else:
            merged.append(list(s))
    # a sliver right after a panel window goes to the shot after it (a panel window never runs past its panel)
    i = 1
    while i < len(merged) - 1:
        s, prv, nxt = merged[i], merged[i - 1], merged[i + 1]
        if (s[1] - s[0] < 0.7 and not s[2].startswith("PIP_") and prv[2].startswith("PIP_")
                and not nxt[2].startswith("PIP_") and nxt[2][0] == s[2][0]):
            nxt[0] = s[0]
            del merged[i]
            continue
        i += 1
    # a LEAD-sized sliver of the other speaker at the very end of a panel window stays on the window's speaker until
    # the panel ends (17편 10:06: 원장A flashed in the window for 2 frames, the cut leading his voice by LEAD)
    i = 1
    while i < len(merged):
        s, prv = merged[i], merged[i - 1]
        if (s[1] - s[0] < 0.2 and s[2].startswith("PIP_") and prv[2].startswith("PIP_") and s[2] != prv[2]
                and (i + 1 == len(merged) or not merged[i + 1][2].startswith("PIP_"))):
            prv[1] = s[1]
            del merged[i]
            continue
        i += 1
    return [s + [None] for s in merged]


def camera_segments(plan, apply_crops=True):
    if getattr(spec, "SOLO", False):
        return solo_segments(plan)
    if getattr(spec, "NODJI", False):
        return duo_segments(plan)
    lines = plan["lines"]
    dur = plan["duration"]
    segs = []
    for i, ln in enumerate(lines):
        a = ln["t0"] - LEAD if i else 0.0
        b = lines[i + 1]["t0"] - LEAD if i + 1 < len(lines) else dur
        mode = "WIDE" if ln["k"] in ("Q", "W") else ln["spk"]
        segs.append([max(0.0, a), b, mode])
    for p in plan["panels"]:
        a, b = p["t0"] - LEAD, p["t1"]
        out = []
        for s in segs:
            if s[1] <= a or s[0] >= b:
                out.append(s)
                continue
            if s[0] < a:
                out.append([s[0], a, s[2]])
            if s[1] > b:
                out.append([b, s[1], s[2]])
            # the window left of the panel shows whoever speaks (a question or reply inside a long panel)
            out.append([max(s[0], a), min(s[1], b), "PIP_" + (s[2] if s[2] in ("M", "F") else p["spk"])])
        segs = sorted(out)
    # merge and smooth very short shots
    merged = []
    for s in segs:
        if s[1] - s[0] <= 1e-6:
            continue
        if merged and merged[-1][2] == s[2]:
            merged[-1][1] = s[1]
        else:
            merged.append(list(s))
    changed = True
    while changed:
        changed = False
        for i, s in enumerate(merged):
            pip_in_pip = s[2].startswith("PIP_") and i > 0 and merged[i - 1][2].startswith("PIP_")
            if s[1] - s[0] < 0.7 and (s[2] in ("M", "F") or pip_in_pip) and i > 0:
                merged[i - 1][1] = s[1]
                del merged[i]
                changed = True
                break
        out = []
        for s in merged:
            if out and out[-1][2] == s[2]:
                out[-1][1] = s[1]
            else:
                out.append(s)
        merged = out
    # per-shot DJI crops (the DJI framing drifts); fall back to the asker's one-shot
    crops_path = os.path.join(W, "analysis", "wide_crops.json")
    crops = json.load(open(crops_path, encoding="utf-8")) if (apply_crops and os.path.exists(crops_path)) else []
    for s in merged:
        s.append(None)
        if s[2] != "WIDE":
            continue
        rec = next((c for c in crops if abs(c["t0"] - s[0]) < 0.05), None)
        if rec is None:
            continue
        if rec.get("fallback"):
            s[2] = rec["spk"]
        else:
            s[3] = tuple(rec["motion"])
    out = []
    for s in merged:
        if out and out[-1][2] == s[2] and out[-1][3] is None and s[3] is None:
            out[-1][1] = s[1]
        else:
            out.append(s)
    return out


def pieces(plan, segs, t_start, t_end):
    # snap camera cuts onto nearby source cuts so no 1-2 frame flashes appear
    bounds = [isl["t0"] for isl in plan["islands"]]
    segs = [list(s) for s in segs]
    for i in range(1, len(segs)):
        c = segs[i][0]
        near = min(bounds, key=lambda x: abs(x - c))
        if abs(near - c) < 0.25:
            segs[i - 1][1] = near
            segs[i][0] = near
    out = []
    for ii, isl in enumerate(plan["islands"]):
        for a, b, mode, mot in segs:
            x0, x1 = max(a, isl["t0"], t_start), min(b, isl["t1"], t_end)
            fa, fb = round(x0 * FPS), round(x1 * FPS)
            if fb - fa <= 0:
                continue
            T = isl["src0"] + (fa / FPS - isl["t0"])
            out.append({"f0": fa, "n": fb - fa, "mode": mode, "T": T, "motion": mot, "isl": ii})
    out.sort(key=lambda p: p["f0"])
    # absorb any remaining tiny piece into a neighbour from the same island
    i = 0
    while i < len(out):
        p = out[i]
        if p["n"] < 3 and len(out) > 1:
            prev = out[i - 1] if i > 0 else None
            nxt = out[i + 1] if i + 1 < len(out) else None
            if prev and prev["isl"] == p["isl"]:
                prev["n"] += p["n"]
                del out[i]
                continue
            if nxt and nxt["isl"] == p["isl"]:
                nxt["f0"] -= p["n"]
                nxt["T"] -= p["n"] / FPS
                nxt["n"] += p["n"]
                del out[i]
                continue
        i += 1
    # explanatory photos: cut pieces at each photo's first and last frame, snapped onto a nearby camera
    # cut so the speaker never flashes for a few frames around a photo
    f_start, f_end = round(t_start * FPS), round(t_end * FPS)
    for k, br in enumerate(plan.get("broll", [])):
        cuts = [p["f0"] for p in out] + [out[-1]["f0"] + out[-1]["n"]]
        edges = []
        for t in (br["t0"], br["t1"]):
            f = round(t * FPS)
            near = min(cuts, key=lambda c: abs(c - f))
            edges.append(near if abs(near - f) <= 6 else f)
        br["f0"], br["f1"] = edges
        fa, fb = max(br["f0"], f_start), min(br["f1"], f_end)
        for f in (fa, fb):
            for i, p in enumerate(out):
                if p["f0"] < f < p["f0"] + p["n"]:
                    head = f - p["f0"]
                    out.insert(i + 1, dict(p, f0=f, n=p["n"] - head, T=p["T"] + head / FPS))
                    p["n"] = head
                    break
        for p in out:
            if fa <= p["f0"] and p["f0"] + p["n"] <= fb:
                p["broll"] = (k, br["file"], p["f0"] - br["f0"], br["f1"] - br["f0"])
    # a photo cuts in and out hard where the shot under it changes (another speaker, a panel, a question shot, the
    # next photo): its 4-frame fade would show a different face for a moment
    for i, p in enumerate(out):
        br = p.get("broll")
        if not br:
            continue
        prev, nxt = (out[i - 1] if i else None), (out[i + 1] if i + 1 < len(out) else None)
        first, last = br[2] == 0, br[2] + p["n"] == br[3]

        def other(q):
            return q is not None and (q["mode"] != p["mode"] or (q.get("broll") or (None,))[0] not in (None, br[0]))
        p["broll"] = br[:4] + (first and other(prev), last and other(nxt))
    # contiguity check
    for a, b in zip(out, out[1:]):
        if a["f0"] + a["n"] != b["f0"]:
            raise SystemExit(f"gap/overlap between pieces at frame {a['f0'] + a['n']} vs {b['f0']}")
    return out


TRANS_N = 6   # frames each side of a spin cut (기획안9 EndingMusicV15)


def transitions(plan, ps):
    """Output frames of the cuts that get 기획안9's spin / blur / white: a question marked trans in the spec whose
    full shot follows a one-shot."""
    cuts = []
    for ln in plan["lines"]:
        if ln["k"] != "Q" or not ln.get("trans"):
            continue
        q0 = round((ln["t0"] - LEAD) * FPS)
        cand = [i for i, p in enumerate(ps) if i and p["mode"] == "WIDE" and ps[i - 1]["mode"] in ("M", "F")
                and abs(p["f0"] - q0) <= 8]
        if cand:
            cuts.append(ps[min(cand, key=lambda i: abs(ps[i]["f0"] - q0))]["f0"])
    return cuts


def split_fx(ps, cuts):
    """Give the TRANS_N frames on each side of a spin cut a piece each with the spin amount u (largest at the cut):
    the outgoing one-shot turns +55 u^2 degrees, the incoming full shot -55 u^2, both scale by 1 + 0.65 u^2 and
    blur 12 u^2 (the Premiere keys of 기획안10's step09_transitions)."""
    for c in cuts:
        for f in list(range(c - TRANS_N + 1, c)) + list(range(c, c + TRANS_N)):
            for edge in (f, f + 1):
                for i, p in enumerate(ps):
                    if p["f0"] < edge < p["f0"] + p["n"]:
                        head = edge - p["f0"]
                        ps.insert(i + 1, dict(p, f0=edge, n=p["n"] - head, T=p["T"] + head / FPS))
                        p["n"] = head
                        break
            p = next(x for x in ps if x["f0"] == f)
            u = (f - (c - TRANS_N)) / TRANS_N if f < c else (c + TRANS_N - f) / TRANS_N
            p["fx"] = (round(u, 4), 1 if f < c else -1)
    return ps


def motion_fx(mode, override, deg):
    """Premiere Motion with a rotation about the clip: scale, pad, rotate, then crop the frame."""
    scale, pad, crop, sar = cams.motion_filter(mode, override=override).split(",")
    return ",".join([scale, pad, f"rotate={deg:.3f}*PI/180:ow=iw:oh=ih:c=black", crop, sar])


BROLL_ZOOM = 0.03     # 기획안9: photo scale 70.4 -> 72.5 % over its length
BROLL_FADE = 4        # frames of opacity fade in and out


def render_piece(i, p, h):
    mot = p.get("motion")
    br = p.get("broll")
    fx = p.get("fx")
    mu = mot if mot else cams.motion_at(p["mode"], p["T"])   # 17편: the framing used is part of the cache name
    gk = cams.GRADE.get(cams.source_for(p["mode"], p["T"])[0])   # and the grade (17편: a stopped run left old ones)
    tag = f"{p['mode']}_{p['f0']}_{p['n']}_{p['T']:.3f}" + f"_{mu[0]}_{mu[1]}_{mu[2]}" + "_tv_g1" \
        + (f"_gr{gk[0]}-{gk[1]}" if gk else "") \
        + (f"_br{br[0]}_{br[2]}_{br[3]}_h{int(br[4])}{int(br[5])}" if br else "") + (f"_fx{fx[0]}_{fx[1]}" if fx else "")
    path = os.path.join(WORK, "pieces", f"p_{tag}.mp4")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return path
    key, s = cams.source_for(p["mode"], p["T"])
    src = os.path.join(cams.SRC, cams.FILES[key][0])
    if fx:
        u, side = fx
        sc, px, py = mot if mot else cams.motion_at(p["mode"], p["T"])
        k = 1 + 0.65 * u * u
        place = motion_fx(p["mode"], (sc * k, px, py), side * 55 * u * u) + f",gblur=sigma={6 * u * u * sc * k / 100:.2f}"
    else:
        place = cams.motion_filter(p["mode"], override=mot or cams.motion_at(p["mode"], p["T"]))
    vf = ("fps=25," + place + cams.grade_filter(key) + (f",scale=-2:{h}" if h != 1080 else "")
          + ",tpad=stop_mode=clone:stop_duration=8"
          # one pixel format for every camera: the 1S7A camera is full-range yuvj420p, the others limited.
          # Mixed formats made the compose filtergraph restart at those cuts (dropped frames, lost overlays).
          + ",scale=out_range=tv,format=yuv420p")
    inputs, graph = ["-ss", f"{s:.4f}", "-i", src], ["-vf", vf]
    if br:
        # photo over the speaker: centre 16:9 crop, slow zoom over the whole photo span, short fades
        _, fn, off, tot, hard_in, hard_out = br
        n, w = p["n"], round(h * 16 / 9 / 2) * 2
        ph = (f"[1:v]crop='min(iw,ih*16/9)':'min(ih,iw*9/16)',scale={2 * w}:{2 * h},"
              f"zoompan=z='1+{BROLL_ZOOM}*({off}+on)/{tot}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={n}:s={w}x{h}:fps=25,"
              f"format=yuva420p")
        if off == 0 and not hard_in:
            ph += f",fade=t=in:st=0:d={BROLL_FADE / FPS}:alpha=1"
        if off + n == tot and not hard_out:
            ph += f",fade=t=out:st={(n - BROLL_FADE) / FPS}:d={BROLL_FADE / FPS}:alpha=1"
        inputs += ["-i", os.path.join(W, "work", "broll", fn)]
        # both streams start at 0 and the photo's last frame repeats, so the seek offset of the camera
        # stream cannot end the overlay one frame early
        graph = ["-filter_complex", f"[0:v]{vf},setpts=PTS-STARTPTS[cam];{ph},setpts=PTS-STARTPTS[ph];"
                 f"[cam][ph]overlay=0:0:eof_action=repeat,format=yuv420p[v]", "-map", "[v]"]
    else:
        graph = ["-map", "0:v:0"] + graph
    subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, *graph,
                    "-frames:v", str(p["n"]), "-an", "-dn", "-sn", "-map_metadata", "-1", "-write_tmcd", "0",
                    "-video_track_timescale", "12800", "-c:v", "h264_videotoolbox", "-b:v", "18M",
                    "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
                    "-color_trc", "bt709", path], check=True)
    return path


# ---------------------------------------------------------------- audio
def wav_read(path):
    with wave.open(path, "rb") as w:
        n, ch = w.getnframes(), w.getnchannels()
        x = np.frombuffer(w.readframes(n), np.int16).astype(np.float32) / 32768
    return x.reshape(-1, ch).mean(axis=1) if ch > 1 else x


def to_wav48(src, dst, ss=None):
    if not os.path.exists(dst):
        cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:a:0", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", dst]
        subprocess.run(cmd, check=True)
    return wav_read(dst)


def mix_audio(plan, total, t_start, t_end, out, cuts=(), voice=""):
    """voice: suffix of the main-mic WAVs to use, e.g. "_enhanced" (Adobe Podcast, made by enhance_import.py)."""
    adir = os.path.join(W, "work", "audio48")
    os.makedirs(adir, exist_ok=True)
    srcs = {}
    for k in sorted({cams.mic_for(isl["src0"])[0] for isl in plan["islands"]}):
        path = os.path.join(adir, k + voice + ".wav")
        if voice and not os.path.exists(path):
            raise SystemExit("no " + path)
        srcs[k] = to_wav48(os.path.join(cams.SRC, cams.FILES[k][0]), path)
    n = int(round(total * SR))
    dlg = np.zeros(n, np.float32)
    fade = int(0.004 * SR)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    for isl in plan["islands"]:
        key, off = cams.mic_for(isl["src0"])
        a = int(round((isl["src0"] - off) * SR))
        b = int(round((isl["src1"] - off) * SR))
        seg = srcs[key][max(0, a):b].copy()
        if isl is plan["islands"][-1]:
            hold, fade_s = getattr(cams, "END_TAIL", (0.35, 0.3))   # a crew voice can follow the last word
            last_word = plan["lines"][-1]["T1"] + hold
            cut = int((last_word - isl["src0"]) * SR)
            if 0 < cut < len(seg):
                tail = min(int(fade_s * SR), len(seg) - cut)
                seg[cut:cut + tail] *= np.linspace(1, 0, tail, dtype=np.float32)
                seg[cut + tail:] = 0
        seg[:fade] *= ramp[:len(seg[:fade])]
        seg[-fade:] *= ramp[::-1][:len(seg[-fade:])]
        o = int(round(isl["t0"] * SR))
        m = min(len(seg), n - o)
        dlg[o:o + m] += seg[:m]
    # BGM: low under speech, up after the last line, fade out with the logo
    bgm = to_wav48(os.path.join(REPO, "BGM", "MP_여유롭게 만나.mp3"), os.path.join(adir, "bgm.wav"))
    reps = int(np.ceil(n / len(bgm)))
    bgm = np.tile(bgm, reps)[:n]
    env = np.full(n, 10 ** (-27 / 20), np.float32)
    t_last = plan["lines"][-1]["t1"]
    a = int(t_last * SR)
    b = int(min(n, (t_last + 1.5) * SR))
    env[a:b] = np.linspace(env[0], 10 ** (-14 / 20), b - a)
    env[b:] = 10 ** (-14 / 20)
    fo = int(1.5 * SR)
    env[-fo:] *= np.linspace(1, 0, fo)
    fi = int(1.0 * SR)
    env[:fi] *= np.linspace(0, 1, fi)
    mix = dlg + bgm * env
    # SFX
    sfx_dir1 = os.path.join(REPO, "SFX_ReferenceV10")
    sfx_dir2 = os.path.join(REPO, "SFX_V6")
    cache = {}

    def sfx(name, t, db):
        if name not in cache:
            d = SFX_CLEAN if name.startswith("SHOW_SFX_") else sfx_dir2 if name.startswith("SHOW_") and not name.startswith("SHOW_REF") else sfx_dir1
            cache[name] = to_wav48(os.path.join(d, name), os.path.join(adir, name))
        s = cache[name] * 10 ** (db / 20)
        o = int(t * SR)
        m = min(len(s), n - o)
        if m > 0:
            mix[o:o + m] += s[:m]
    # 기획안9's sounds per emphasis kind (build_premiere.py step 6)
    style_sfx = {"title": ("SHOW_SFX_sparkle.wav", -10), "pastel": ("SHOW_SFX_sparkle.wav", -11),
                 "num": ("SHOW_SFX_pop.wav", -13), "yellow": ("SHOW_SFX_pop.wav", -13),
                 "bq": ("SHOW_SFX_brush.wav", -11), "beq": ("SHOW_SFX_brush.wav", -11), "two": ("SHOW_SFX_brush.wav", -11),
                 "red": ("SHOW_SFX_alert.wav", -11), "brush": ("SHOW_SFX_brush2.wav", -10)}
    for k, ln in enumerate(plan["lines"]):
        if ln["k"] == "E" and ln["style"] in style_sfx:
            nm, db = style_sfx[ln["style"]]
            sfx(nm, ln["t0"], db)
        elif ln["k"] == "Q":
            sfx("SHOW_SFX_question.wav", q_span(plan, k)[0], -13)
    for c in cuts:   # whoosh with the spin, from the flash's first frame
        sfx("SHOW_SFX_whoosh.wav", (c - TRANS_N) / FPS, -15)
    for p in plan["panels"]:
        sfx("SHOW_SFX_whoosh.wav", p["t0"] - LEAD, -15)
        for it in p["items"]:
            sfx("SHOW_SFX_pop.wav", it["t0"], -14)
    a, b = int(t_start * SR), int(min(t_end, total) * SR)
    seg = np.clip(mix[a:b], -1, 1)
    st = np.stack([seg, seg], axis=1)
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- subtitles (v6: 기획안9 bar and sizes)
# Sizes below are em pixels: the 기획안9 Premiere values (font size x scale).
# libass sizes a font by winAscent+winDescent, so ass_header converts each em to an ASS size.
YEL = (255, 231, 82)         # 기획안9 Yellow template
D9_GREEN = (24, 99, 74)      # accent of the bold emphasis and the calligraphy
MINT, PINK = (174, 231, 160), (255, 174, 198)   # pastel: first accent group mint, second pink, white between
RED = (192, 18, 22)
QACC = (255, 245, 142)       # accent of the question text
BAR_PNG = {"F": "bar_green_v2.png", "M": "bar_brown_v2.png"}   # 기획안9 caption bars (StyleV2)
BAR_BOX = (262, 898, 1659, 992)      # opaque extent of those PNGs; name/caption separator at x 558
BAR_CY = 945
NAME_X, CAP_X, CAP_MAXW = 305, 1110, 1040   # name left of the separator, caption centred right of it
# emphasis rest positions as 기획안10's Premiere export shows them (measured 2026-10-30): glyphs centred near 880 px,
# yellow 17 px lower (30 px when short), tags centred at 787 px (6 px lower over yellow), their box 15 px left of the
# emphasis. EMPH_DY nudges a font whose line box centres its glyphs differently (from rendered test frames).
EMPH_Y = 880
TAG_Y = 787
EMPH_MAXW = 1740
# per template, from test renders of the export's own sentences (2026-10-30): calligraphy sits higher, red lower
EMPH_DY = {"BrushK": -16, "BrushW": -16, "BrushK2": -8, "BrushB": -8, "Red": 14, "Hand": -21}
RED_TOP, RED_BOTTOM = (55, 0, 0), (205, 5, 5)   # the Red template fills its letters top to bottom
FONT_KEY = {"NanumSquare Bold": "NanumSquareB", "NanumSquare ExtraBold": "NanumSquareEB",
            "Paperlogy 9 Black": "Paperlogy-9Black", "SB Aggro Bold": "SBAggroB", "NanumBrush": "NanumBrush",
            "Freesentation 9 Black": "Freesentation-9Black", "Chosun Centennial": "ChosunCentennial",
            "GyeonggiBatang Bold": "GyeonggiBatangB", "Nanum Brush Script": "NanumBrush"}
# name: font, em, primary, outline colour, outline, shadow, border style, shadow alpha
# Emphasis styles are 기획안9's templates (build_premiere.py's style table): em = Premiere size / 2, outline =
# stroke / 2, shadow opacity as the template's.
STYLES = {
    "Dlg": ("NanumSquare Bold", 40, WHITE, BLACK, 0, 0, 1, 0x80),
    "Name": ("NanumSquare ExtraBold", 40, WHITE, BLACK, 0, 0, 1, 0x80),
    "Role": ("NanumSquare Bold", 30, (225, 225, 225), BLACK, 0, 0, 1, 0x80),
    "QTxt": ("Paperlogy 9 Black", 93, WHITE, (20, 50, 30), 2.5, 0, 1, 0x80),
    "QLet": ("SB Aggro Bold", 117.5, (30, 77, 43), BLACK, 0, 0, 1, 0x80),
    "PTitle": ("SB Aggro Bold", 66, WHITE, BLACK, 0, 0, 1, 0x80),
    "PItem": ("Paperlogy 9 Black", 55, (29, 77, 53), BLACK, 0, 0, 1, 0x80),
    "PNote": ("NanumSquare Bold", 18, (130, 130, 130), BLACK, 0, 0, 1, 0x80),
    "Mixed": ("Paperlogy 9 Black", 114, WHITE, BLACK, 4.5, 2.5, 1, 0x4D),
    "Pastel": ("Paperlogy 9 Black", 115, WHITE, BLACK, 4, 2, 1, 0x26),
    "Yellow": ("Freesentation 9 Black", 130, YEL, BLACK, 5, 2.5, 1, 0x00),
    "BrushK": ("Chosun Centennial", 119, BLACK, WHITE, 10, 2.5, 1, 0x4D),
    "BrushK2": ("Chosun Centennial", 110, BLACK, WHITE, 10, 2.5, 1, 0x4D),
    "BrushW": ("Chosun Centennial", 104, WHITE, BLACK, 4, 2.5, 1, 0x4D),
    "BrushB": ("Chosun Centennial", 104, BLACK, WHITE, 10, 2.5, 1, 0x4D),
    "Red": ("SB Aggro Bold", 111, RED, WHITE, 4.5, 5, 1, 0x00),
    "QuoteSh": ("GyeonggiBatang Bold", 107, BLACK, BLACK, 0, 0, 1, 0x80),
    "Quote": ("GyeonggiBatang Bold", 107, WHITE, (32, 32, 32), 4, 0, 1, 0x80),
    "Glow": ("Nanum Brush Script", 162, WHITE, (255, 200, 50), 17, 0, 1, 0x80),   # golden glow under the Hand line
    "Hand": ("Nanum Brush Script", 162, WHITE, (90, 57, 19), 3.5, 1, 1, 0x66),
    "End": ("Nanum Brush Script", 162, (255, 252, 238), (104, 75, 13), 3.5, 1.5, 1, 0x59),
    "TagK": ("NanumSquare ExtraBold", 42, WHITE, BLACK, 5, 0, 3, 0x00),
    "TagC": ("NanumSquare ExtraBold", 42, BLACK, (238, 238, 203), 5, 0, 3, 0x00),
}
# emphasis kind -> (ASS style, template whose entrance keys it takes, accent colours by group)
EMPH = {
    "hl": ("Mixed", "Mixed", [D9_GREEN]), "mixed": ("Mixed", "Mixed", [D9_GREEN]), "title": ("Mixed", "Mixed", []),
    "pastel": ("Pastel", "Pastel", [MINT, PINK]), "num": ("Yellow", "Yellow", []), "yellow": ("Yellow", "Yellow", []),
    "bq": ("BrushK", "Brush", [D9_GREEN]), "beq": ("BrushK2", "BrushV12", [D9_GREEN]),
    "red": ("Red", "Red", []), "quote": ("Quote", "Quote", []), "brush": ("Hand", "Hand", []),
}
TWO = [("BrushW", "Brush"), ("BrushB", "BrushV12")]   # 'A||B': white calligraphy, then black
# 기획안9 entrance keys (records/current_sequence.json via build_premiere.py), [frame, value] from the clip start:
# opacity %, offset (dx, dy as frame fractions), scale (50 = 100 %)
OP3 = [0, 70.4, 96.3, 100]
OP5 = [0, 48.8, 78.4, 93.6, 99.2, 100]
OP6 = [0, 42.1, 70.4, 87.5, 96.3, 99.5, 100]
OP9 = [0, 29.8, 52.9, 70.4, 82.9, 91.2, 96.3, 98.9, 99.9, 100]
RISE = [0.05313, 0.03025, 0.01532, 0.00658, 0.00226, 0.0006, 0.00008, 0]
GROW = [46, 47.95, 49.14, 49.74, 49.97, 50]
POP_DY = [0.0544, 0.01014, -0.00617, -0.0085, -0.00359, -0.00106, -0.00013, 0]
POP_SC = [42, 48.51, 50.91, 51.25, 50.53, 50.16, 50.02, 50]
SOFT = [0.01852, 0.01391, 0.01014, 0.00712, 0.00477, 0.00301, 0.00174, 0.00089, 0.00038, 0.00011, 0.00001, 0]
ITEM = [0.01481, 0.00857, 0.00439, 0.00185, 0.00055, 0.00007, 0]
TAG_DX = [-0.01042, -0.00533, -0.00225, -0.00067, -0.00008, 0]
BRUSH_DY = [-0.051, -0.01916, -0.00281, 0.00322, 0.00408, 0.00121, 0.00015, 0]
BRUSH_SC = [57.5, 52.82, 50.41, 49.53, 49.4, 49.82, 49.98, 50]
QBAR_DX = [-0.02917, -0.01954, -0.0123, -0.00712, -0.00365, -0.00154, -0.00046, -0.00006, 0]


def _k(vals):
    return [[f, v] for f, v in enumerate(vals)]


ANIM = {
    "Mixed": {"op": _k(OP3), "dy": _k(RISE), "sc": _k(GROW)},
    "Pastel": {"op": _k(OP3), "dy": [[0, 0.016], [5, 0]], "sc": _k(GROW)},
    "Yellow": {"op": [[0, 0], [1, 100]], "dy": _k(POP_DY), "sc": _k(POP_SC)},
    "Red": {"op": [[0, 0], [1, 100]], "dy": _k(POP_DY), "sc": _k(POP_SC)},
    "Hand": {"op": _k(OP9), "dy": _k(SOFT)},
    "Quote": {"op": _k(OP9), "dy": _k(SOFT)},
    "Brush": {"op": [[0, 35], [1, 100]], "dy": _k(BRUSH_DY), "sc": _k(BRUSH_SC)},
    "BrushV12": {"op": [[0, 0], [2, 100]], "dy": [[0, 0.016], [2, 0.005], [5, 0]], "sc": [[0, 48], [2, 50.8], [5, 50]]},
    "Tag": {"op": _k(OP3), "dx": _k(TAG_DX)},
    "ptitle": {"op": _k(OP5)},
    "pitem": {"op": _k(OP5), "dy": _k(ITEM)},
    "qbar": {"op": _k(OP6), "dx": _k(QBAR_DX)},
}


def kv(keys, f, default):
    """Value of [frame, value] keys at frame f (linear between keys, held after the last)."""
    if not keys:
        return default
    if f >= keys[-1][0]:
        return keys[-1][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            return v0 + (v1 - v0) * (f - f0) / (f1 - f0)
    return keys[0][1]


def anim_len(name):
    return max(k[-1][0] for k in ANIM[name].values())


def ass_size(style, em=None):
    font, e = STYLES[style][0], STYLES[style][1]
    return (e if em is None else em) / fonts.ass_em(FONT_KEY[font])


def em_of(style):
    return STYLES[style][1]


def font_of(style):
    return FONT_KEY[STYLES[style][0]]


def ass_header():
    out = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "WrapStyle: 2",
           "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
           "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
           "MarginR, MarginV, Encoding"]
    for name, (font, _, pc, oc, bord, shad, bs, sa) in STYLES.items():
        out.append(f"Style: {name},{font},{ass_size(name):.1f},{ass_col(pc)},{ass_col(pc)},{ass_col(oc)},"
                   f"{ass_col(BLACK, sa)},0,0,0,0,100,100,0,0,{bs},{bord},{shad},5,10,10,10,1")
    out += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    return out


def accent_text(text, acc, base, accs):
    """Colour accent groups (acc 'a|b') inside text: group i takes accs[i] (the last colour for the rest)."""
    if not acc or not accs:
        return esc(text)
    res = esc(text)
    groups = [x for x in acc.split("|") if x and x in text]
    for i, ptn in enumerate(groups):
        col = accs[min(i, len(accs) - 1)]
        res = res.replace(esc(ptn), "{\\c%s}%s{\\c%s}" % (ass_col(col), esc(ptn), ass_col(base)), 1)
    return res


def fit_em(text, style, maxw, em=None):
    """Shrink a style's em so text fits maxw (long lines), never grow."""
    em = em or em_of(style)
    w = fonts.width(text, font_of(style), em)
    return (em * maxw / w if w > maxw else em), min(w, maxw)


def build_ass(plan, gfx, shift, t_end, path):
    ev = []

    def add(t0, t1, style, x, y, text, an=5, layer=1, extra=""):
        a, b = t0 - shift, min(t1, t_end) - shift
        if b <= 0 or a >= t_end - shift or b - a <= 0:
            return
        ev.append(f"Dialogue: {layer},{ts(a)},{ts(b)},{style},,0,0,0,,{{\\an{an}\\pos({x:.1f},{y:.1f}){extra}}}{text}")

    def animated(t0, t1, style, x, y, text, anim, an=5, layer=3, extra="", base_a=(0, 0)):
        """A caption with its template's entrance keys: one event per animated frame, then the resting one."""
        keys = ANIM[anim]
        n = anim_len(anim)
        t0 = round(t0 * FPS) / FPS
        sa = STYLES[style][7]
        for f in range(n):
            a = t0 + f / FPS
            if a >= t1 - 1e-6:
                return
            op = kv(keys.get("op"), f, 100) / 100
            dx = kv(keys.get("dx"), f, 0) * 1920
            dy = kv(keys.get("dy"), f, 0) * 1080
            sc = kv(keys.get("sc"), f, 50) * 2
            al = "\\1a&H%02X&\\3a&H%02X&\\4a&H%02X&" % tuple(round(255 - (255 - v) * op) for v in (*base_a, sa))
            add(a, min(a + 1 / FPS, t1), style, x + dx, y + dy, text, an=an, layer=layer,
                extra=extra + f"\\fscx{sc:.1f}\\fscy{sc:.1f}" + al)
        add(t0 + n / FPS, t1, style, x, y, text, an=an, layer=layer, extra=extra)

    names = plan["names"]
    # the last "감사합니다." is said once on screen: the ending line takes its place (one utterance, one caption)
    last = plan["lines"][-1]
    thanks = last if last["k"] == "L" and re.sub(r"[^가-힣]", "", last["text"]) == "감사합니다" else None
    # caption bars: 기획안9 keeps the full bar under a panel too (user, 2026-10-22: "like the other captions")
    pieces_ = [(ln["show0"], ln["show1"], ln["spk"], ln["text"]) for ln in plan["lines"]
               if ln["k"] in ("L", "W") and ln is not thanks]
    spans = []
    for a, b, spk, _ in pieces_:
        if spans and spans[-1][2] == spk and a - spans[-1][1] < 0.05:
            spans[-1][1] = b
        else:
            spans.append([a, b, spk])
    q_starts = sorted(ln["t0"] - LEAD for ln in plan["lines"] if ln["k"] == "Q")

    def upto_q(a, b):
        """A question bar covers the caption bar: bar, name and line end where it starts."""
        return min([b] + [q for q in q_starts if a < q < b])
    p_starts = sorted(p["t0"] - LEAD for p in plan["panels"])

    def upto_panel(a, b):
        """An emphasis ends where a panel's title comes in (the caption bar stays under the panel)."""
        return min([b] + [q for q in p_starts if a < q < b])
    for a, b, spk in spans:
        nm, job = names[spk]
        b = upto_q(a, b)
        add(a, b, "Name", NAME_X, BAR_CY, esc(nm), an=4, layer=2)
        add(a, b, "Role", NAME_X + fonts.width(nm, "NanumSquareEB", em_of("Name")) + 12, BAR_CY + 2, esc(job),
            an=4, layer=2)
    for a, b, spk, text in pieces_:
        em, _ = fit_em(text, "Dlg", CAP_MAXW)
        fs = "" if em == em_of("Dlg") else "\\fs%.1f" % ass_size("Dlg", em)
        add(a, upto_q(a, b), "Dlg", CAP_X, BAR_CY, esc(text), layer=2, extra=fs)

    for k, ln in enumerate(plan["lines"]):
        if ln["k"] == "Q":
            g = gfx["q"][ln["bar"]]
            q0, q1 = q_span(plan, k)
            animated(q0, q1, "QLet", g["q_cx"], g["cy"] - 2, "Q", "qbar", layer=2)
            animated(q0, q1, "QTxt", g["cx"], g["cy"] + 4, accent_text(ln["bar"], ln.get("acc"), WHITE, [QACC]), "qbar",
                     layer=2)
        elif ln["k"] == "E":
            t0 = ln["show0"]
            t1 = upto_panel(t0, upto_q(t0, ln["show1"]))
            text = ln["text"]
            two = "||" in text
            parts = text.replace("||", "|").split("|")
            weights = [max(1, len(p)) for p in parts]
            # a part comes in with its words when the spec says where (E(..., at=)), else by its length
            bounds = None
            if ln.get("part_t") and len(ln["part_t"]) == len(parts) - 1:
                bounds = [t0] + [min(max(x, t0), t1) for x in ln["part_t"]] + [t1]
            cur = t0
            for i, part in enumerate(parts):
                d = (bounds[i + 1] - bounds[i]) if bounds else (t1 - t0) * weights[i] / sum(weights)
                if two:
                    st, anim = TWO[min(i, 1)]
                    accs = [D9_GREEN]
                else:
                    st, anim, accs = EMPH[ln["style"]]
                em0 = em_of(st)
                y = EMPH_Y + EMPH_DY.get(st, 0)
                if st == "Yellow":   # 기획안9 sets yellow lines lower, short ones larger and lower
                    short = len(part.replace(" ", "")) <= 5
                    em0, y = (146 if short else em0), y + (30 if short else 17)
                em, w = fit_em(part, st, EMPH_MAXW, em0)
                fs = "" if em == em_of(st) else "\\fs%.1f" % ass_size(st, em)
                body = accent_text(part, ln.get("acc"), STYLES[st][2], accs)
                if st == "Quote":   # soft drop shadow under the slanted serif, as the Quote template
                    animated(cur, cur + d, "QuoteSh", 960 + 3, y + 3, esc(part), anim, layer=3,
                             extra=fs + "\\blur6\\fax-0.12", base_a=(0x26, 0x26))
                    animated(cur, cur + d, "Quote", 960, y, body, anim, layer=4, extra=fs + "\\fax-0.12")
                elif st == "Red":
                    animated(cur, cur + d, st, 960, y, body, anim, extra=fs + "\\fax-0.12\\blur0.6")
                    # the gradient: bands of the fill over the resting letters, dark red at the top to bright red
                    rest = round(cur * FPS) / FPS + anim_len(anim) / FPS
                    half = em * 0.42
                    for j in range(8):
                        u = (j + 0.5) / 8
                        col = tuple(round(a + (b - a) * u) for a, b in zip(RED_TOP, RED_BOTTOM))
                        y0, y1 = y - half + 2 * half * j / 8, y - half + 2 * half * (j + 1) / 8
                        add(rest, cur + d, st, 960, y, esc(part), layer=4,
                            extra=fs + "\\fax-0.12\\bord0\\shad0\\c%s\\clip(0,%.1f,1920,%.1f)" % (ass_col(col), y0, y1))
                elif st == "Hand":
                    animated(cur, cur + d, "Glow", 960, y, esc(part), anim, layer=3,
                             extra=fs + "\\b1\\blur13\\1a&HFF&\\3a&H10&", base_a=(0xFF, 0x10))
                    animated(cur, cur + d, st, 960, y, body, anim, layer=4, extra=fs + "\\b1")
                else:
                    animated(cur, cur + d, st, 960, y, body, anim, extra=fs + "\\blur0.6")
                if i == 0 and ln.get("tag"):
                    left = 960 - w / 2
                    animated(cur, cur + d, "TagC" if st == "Pastel" else "TagK", max(80, left + 2),
                             TAG_Y + (6 if st == "Yellow" else 0), esc(ln["tag"]), "Tag", an=4, layer=3)
                cur += d
    for i, p in enumerate(plan["panels"]):
        g = gfx["panel"][i]
        animated(p["t0"] - LEAD, p["t1"], "PTitle", g["cx"], g["cy"] + 2, esc(p["title"]), "ptitle", layer=2)
        n = len(p["items"])
        # 17편: a five-row panel at 132 put its fifth row (y 896) under the dialogue bar (from y 908); 116 keeps it at 832
        step = 157 if n <= 3 else (132 if n == 4 else 116)
        for j, it in enumerate(p["items"]):
            em, _ = fit_em(it["text"], "PItem", 1000)
            fs = "" if em == em_of("PItem") else "\\fs%.1f" % ass_size("PItem", em)
            animated(it["t0"], p["t1"], "PItem", g["cx"], 368 + step * j, esc(it["text"]), "pitem", layer=2, extra=fs)
        if p.get("note"):
            animated(p["t0"] - LEAD, p["t1"], "PNote", g["cx"], 868, esc(p["note"]), "ptitle", layer=2)
    # ending thank-you: the Hand template in cream with a brown edge (기획안9 / build_premiere END_THANKS)
    t_last = plan["lines"][-1]["t1"]
    add(thanks["show0"] if thanks else t_last + 0.3, t_last + END_THANKS, "End", 960, EMPH_Y + EMPH_DY["Hand"] - 43, "시청해 주셔서 감사합니다!", layer=3,
        extra="\\b1\\fad(200,160)")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(ass_header() + ev) + "\n")
    return [(a, upto_q(a, b), spk) for a, b, spk in spans]


def q_span(plan, k):
    """A question bar from its full shot's start (LEAD before the question) to the next line's."""
    lines = plan["lines"]
    ln = lines[k]
    nxt = next((x for x in lines[k + 1:] if x["t0"] > ln["t0"] + 0.01), None)
    return ln["t0"] - LEAD, (nxt["t0"] - LEAD) if nxt else ln["show1"]


# ---------------------------------------------------------------- graphics track
def over(dst, src):
    """Straight-alpha RGBA 'src over dst' (uint8 arrays)."""
    sa = src[..., 3:4].astype(np.float32) / 255
    da = dst[..., 3:4].astype(np.float32) / 255
    oa = sa + da * (1 - sa)
    rgb = (src[..., :3] * sa + dst[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    return np.concatenate([rgb, oa * 255], axis=2).round().astype(np.uint8)


FLASH = os.path.join(REPO, "..", "EndingMusicV15", "warm_flash.png")   # 기획안9's warm white (EndingMusicV15)
FLASH_OP = [0, 6, 40, 92, 40, 6, 0]   # its opacity every 2 frames over the 12 frames around the cut


def shifted(png, dx, op, out):
    """A copy of an RGBA still moved dx px to the right with its opacity scaled (for entrance frames)."""
    if not os.path.exists(out):
        arr = load_png(png)
        res = np.zeros_like(arr)
        dx = int(round(dx))
        if dx >= 0:
            res[:, dx:] = arr[:, :arr.shape[1] - dx]
        else:
            res[:, :dx] = arr[:, -dx:]
        res[..., 3] = np.round(res[..., 3] * op).astype(np.uint8)
        save_png(res, out)
    return out


def gfx_track(plan, gfx, bars, total, t_start, n_frames, path, flashes=()):
    """Every PNG graphic (caption bars, panels, Q bars, ending logo) as one concat-of-stills track with
    frame-exact durations: a blank still between, a composite where graphics overlap (a panel and the
    compact caption bar). Overlaying a dozen looped stills instead made ffmpeg drop frames at camera
    cuts ("-loop 1" inputs) or skip the graphic entirely (loop filter)."""
    gdir = os.path.join(W, "work", "gfx")
    blank = os.path.join(gdir, "blank.png")
    if not os.path.exists(blank):
        save_png(np.zeros((1080, 1920, 4), np.uint8), blank)
    # (t0, t1, png, z): panels under caption bars under Q bars under the logo
    items = [(p["t0"] - LEAD, p["t1"], gfx["panel"][i]["png"], 0) for i, p in enumerate(plan["panels"])]
    for a, b, spk in bars:
        items.append((a, b, os.path.join(REPO, "StyleV2", BAR_PNG[spk]), 1))
    # question bars slide in with their text (기획안9 qbar keys: opacity OP6, offset QBAR_DX)
    n_in = anim_len("qbar")
    for k, ln in enumerate(plan["lines"]):
        if ln["k"] == "Q":
            q0, q1 = q_span(plan, k)
            q0 = round(q0 * FPS) / FPS
            png = gfx["q"][ln["bar"]]["png"]
            for f in range(n_in):
                op = kv(ANIM["qbar"]["op"], f, 100) / 100
                dx = kv(ANIM["qbar"]["dx"], f, 0) * 1920
                fp = shifted(png, dx, op, png[:-4] + f"_in{f}.png")
                items.append((q0 + f / FPS, q0 + (f + 1) / FPS, fp, 2))
            items.append((q0 + n_in / FPS, q1, png, 2))
    # warm white flash over the spin transitions (under panels, bars and captions, as on 기획안9's V3)
    for c in flashes:
        for f in range(13):
            op = kv([[2 * i, v] for i, v in enumerate(FLASH_OP)], f, 0) / 100
            if op <= 0:
                continue
            fp = shifted(FLASH, 0, op, os.path.join(gdir, f"flash_{round(op * 100):03d}.png"))
            items.append(((c - 6 + f) / FPS, (c - 5 + f) / FPS, fp, -1))
    # ending logo, faded in over 0.6 s (15 frames)
    logo = os.path.join(gdir, "logo_1080.png")
    if not os.path.exists(logo):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(REPO, "클라이언트_승인로고_엔딩.png"),
                        "-vf", "scale=1920:1080:flags=lanczos,format=rgba", logo], check=True)
    t_logo = total - END_LOGO
    arr = load_png(logo)
    for k in range(15):
        fp = os.path.join(gdir, f"logo_fade_{k:02d}.png")
        if not os.path.exists(fp):
            a = arr.copy()
            a[..., 3] = round(255 * (k + 1) / 15)
            save_png(a, fp)
        items.append((t_logo + k / FPS, t_logo + (k + 1) / FPS, fp, 3))
    items.append((t_logo + 15 / FPS, total, logo, 3))
    marks = []
    for a, b, png, z in items:
        f0 = max(0, round((a - t_start) * FPS))
        f1 = min(n_frames, round((b - t_start) * FPS))
        if f1 > f0:
            marks.append((f0, f1, z, png))
    cuts = sorted({0, n_frames, *[m[0] for m in marks], *[m[1] for m in marks]})
    combos, segs = {}, []
    for f0, f1 in zip(cuts, cuts[1:]):
        act = tuple(m[3] for m in sorted((m for m in marks if m[0] <= f0 and m[1] >= f1), key=lambda m: m[2]))
        if not act:
            png = blank
        elif len(act) == 1:
            png = act[0]
        else:
            if act not in combos:
                fp = os.path.join(gdir, "combo_%s.png" % "_".join(os.path.splitext(os.path.basename(x))[0] for x in act))
                img = load_png(act[0])
                for x in act[1:]:
                    img = over(img, load_png(x))
                save_png(img, fp)
                combos[act] = fp
            png = combos[act]
        if segs and segs[-1][2] == png:
            segs[-1][1] = f1
        else:
            segs.append([f0, f1, png])
    out = ["ffconcat version 1.0"]
    for f0, f1, png in segs:
        out += [f"file '{png}'", f"duration {(f1 - f0) / FPS:.2f}"]
    out.append(f"file '{blank}'")  # concat needs a final entry for the last duration to count
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return len(marks), len(combos)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=1e9)
    ap.add_argument("--out", default=os.path.join(W, "preview", f"{cams.EP}_미리보기.mp4"))
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--voice", default="", help='main-mic WAV suffix, e.g. "_enhanced"')
    ap.add_argument("--remux", help="an earlier render of the same plan: keep its picture, write only the new sound")
    args = ap.parse_args()
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    total = plan["lines"][-1]["t1"] + END_THANKS + END_LOGO
    # extend the last island so the video covers the ending
    last = plan["islands"][-1]
    need = total - last["t1"]
    last["src1"] += need
    last["t1"] = round(total, 4)
    plan["duration"] = total
    t_start, t_end = args.start, min(args.end, total)
    tag = f"{int(t_start)}_{int(t_end)}_{args.height}"
    global WORK
    WORK = os.path.join(W, "work", "preview", tag)
    os.makedirs(os.path.join(WORK, "pieces"), exist_ok=True)
    os.makedirs(os.path.join(W, "work", "gfx"), exist_ok=True)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    # graphics
    gfx = {"q": {}, "panel": []}
    for ln in plan["lines"]:
        if ln["k"] == "Q" and ln["bar"] not in gfx["q"]:
            png = os.path.join(W, "work", "gfx", f"q_{len(gfx['q']):02d}.png")
            cx, cy, q_cx = make_qbar(ln["bar"], png)
            gfx["q"][ln["bar"]] = {"png": png, "cx": cx, "cy": cy, "q_cx": q_cx}
    for i, p in enumerate(plan["panels"]):
        side = panel_side(p)
        png = os.path.join(W, "work", "gfx", f"panel_{i:02d}" + ("_L" if side == "L" else "") + ".png")
        cx, cy = make_panel(p["title"], png, side)
        gfx["panel"].append({"png": png, "cx": cx, "cy": cy})

    # video pieces
    segs = camera_segments(plan)
    ps = pieces(plan, segs, t_start, t_end)
    cuts = transitions(plan, ps)
    ps = split_fx(ps, cuts)
    print(f"{len(ps)} pieces, {len(segs)} camera segments, {len(cuts)} spin transitions", flush=True)
    if args.remux:
        mixwav = os.path.join(WORK, f"mix{args.voice}.wav")
        mix_audio(plan, total, t_start, t_end, mixwav, cuts, args.voice)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", args.remux, "-i", mixwav, "-map", "0:v:0", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out],
                       check=True)
        print("wrote", args.out, flush=True)
        return
    with ThreadPoolExecutor(4) as ex:
        paths = list(ex.map(lambda ip: render_piece(ip[0], ip[1], args.height), enumerate(ps)))
    lst = os.path.join(WORK, "list.txt")
    with open(lst, "w") as f:
        for pth in paths:
            f.write(f"file '{pth}'\n")
    base = os.path.join(WORK, "base.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v:0", "-c", "copy",
                    "-video_track_timescale", "12800", base], check=True)
    nf = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                             "stream=nb_read_packets", "-of", "csv=p=0", base], capture_output=True, text=True).stdout.strip())
    want = sum(p["n"] for p in ps)
    print(f"base frames {nf} / expected {want}", flush=True)
    if nf != want:
        raise SystemExit("frame count mismatch in base video")

    # audio
    mixwav = os.path.join(WORK, "mix.wav")
    mix_audio(plan, total, t_start, t_end, mixwav, cuts, args.voice)

    # subtitles
    ass = os.path.join(WORK, "subs.ass")
    bars = build_ass(plan, gfx, t_start, t_end, ass)

    # graphics: one CFR track overlaid once (see gfx_track)
    gtxt = os.path.join(WORK, "gfx.txt")
    ng, nc = gfx_track(plan, gfx, bars, total, t_start, want, gtxt, cuts)
    sc = args.height / 1080
    inputs = ["-i", base, "-i", mixwav, "-f", "concat", "-safe", "0", "-i", gtxt]
    chain = ["[0:v]settb=1/25[b0]",
             "[2:v]" + (f"scale=-2:{args.height}," if sc != 1 else "") + "fps=25,format=rgba,settb=1/25[g]",
             "[b0][g]overlay=0:0:eof_action=pass[vg]"]
    sub = f"subtitles=filename='{ass}':fontsdir='{os.path.join(W, 'work', 'fonts')}'" + \
          (f":original_size=1920x1080" if sc != 1 else "")
    chain.append(f"[vg]{sub}[vs]")
    cur = "[vs]"
    print(f"{ng} graphics on one track ({nc} composites)", flush=True)
    fc = ";".join(chain)
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", cur, "-map", "1:a", "-fps_mode", "passthrough",
           "-c:v", "h264_videotoolbox", "-b:v", "8M" if args.height >= 1080 else "3M", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", args.out]
    json.dump(cmd, open(os.path.join(WORK, "compose_cmd.json"), "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run(cmd, check=True)
    nf = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                             "stream=nb_read_packets", "-of", "csv=p=0", args.out], capture_output=True, text=True).stdout.strip())
    print(f"final frames {nf} / expected {want}", flush=True)
    print("wrote", args.out, flush=True)


if __name__ == "__main__":
    main()
