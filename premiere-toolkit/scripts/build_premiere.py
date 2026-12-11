"""Write the data files for the 기획안11/12 Premiere build: the preview v3 composition (analysis/edit_plan.json) with
기획안9's templates and values and the Adobe Podcast voice.

Usage: build_premiere.py [--copy]   (after build_plan.py; reuses the preview renderer's layout functions)
  --copy  also put the assets next to the project on the drive (graphics, photos, sounds, voice, templates);
          files already there with the same content are not rewritten
Then run the steps in order with run_premiere.py (see premiere/README.md).

Made from 기획안10's build_premiere.py. Where the 11/12 preview renderer differs, this follows the renderer:
- A1 is the Adobe Podcast voice (work/audio48/<mic>_enhanced.wav, enhance_import.py) as a stereo copy, like the
  camera's own stereo track; the camera mic itself goes on A5, muted, to bring back where Enhance sounds wrong.
  The last clip fades out after the last word as cams.END_TAIL.
- a panel's speaker window shows whoever speaks; a photo cuts in or out without its fade where the shot under it
  changes (render_preview.pieces)
- spin transitions only on the questions marked trans in the spec (render_preview.transitions)
- a question bar runs from its full shot's start to the next line (render_preview.q_span)
- the last "감사합니다." has no caption bar: the ending line comes in with it
- an emphasis ends where a question bar or a panel comes in; a two-part one switches where the spec says (at=)
- caption bars are the editable bar template (make_bar_mogrt.py), put on V5 in time order before the question bars
- one-shot colour: 기획안9's Lumetri as in 기획안10, the exposure per camera file matched to the preview's wall level
  (calibrate_lumetri.py writes analysis/lumetri_exposure.json)
Caption values follow 기획안9 records/current_sequence.json (font size x Motion scale 50 = 1080p em):
name NanumSquareEB 80, role NanumSquareB 60, dialogue NanumSquareB 80, question Paperlogy 186 / Q SBAggro 235,
panel title SBAggro 132, items Paperlogy 110, tags NanumSquareEB 84, ending NanumBrush 324.
"""
import copy
import filecmp
import json
import math
import os
import re
import shutil
import sys
import unicodedata
import uuid
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cams  # noqa: E402
import fonts  # noqa: E402
import make_bar_mogrt  # noqa: E402
import render_preview as rp  # noqa: E402

W = os.path.dirname(HERE)
REPO = rp.REPO
FOLDER, NAME, SEQ = {"기획안11": ("기획안 11", "클라이언트11_불면_편집", "11_불면_v3편집"),
                     "기획안12": ("기획안12", "클라이언트12_4기말기_편집", "12_4기말기_v3편집"),
                     "기획안13": ("기획안 13", "클라이언트13_생활비지원_편집", "13_생활비지원_v1편집"),
                     "기획안15": ("기획안 15", "클라이언트15_먹지말라는음식_편집", "15_먹지말라는음식_v1편집"),
                     "기획안16": ("기획안 16", "클라이언트16_항암중운동_편집", "16_항암중운동_v1편집"),
                     "기획안17": ("기획안 17", "클라이언트17_겨울열_편집", "17_겨울열_v1편집")}[cams.EP]
SOLO = getattr(rp.spec, "SOLO", False)
NEW = SOLO or getattr(rp.spec, "NODJI", False)   # 13편~: v2 bars, 46 px dialogue with yellow key words
DLG_SIZE = 92            # dialogue 46 px (Normal56 size 92 at Motion 50), 11·12편 자막 다듬기 (was 80 = 40 px)
ACCENT = [255, 226, 100] # dialogue key-word yellow, 11·12편

PROJ_DIR = f"{cams.DRIVE}/client/{FOLDER}/편집"
PROJ = f"{PROJ_DIR}/{NAME}.prproj"
PRESET = ("/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app/Contents/Settings/SequencePresets/"
          "HD 1080p/HD 1080p 25 fps.sqpreset")
ADIR = PROJ_DIR + "/Assets"
TDIR = PROJ_DIR + "/Templates"
OUT = os.path.join(W, "premiere", "data")
D9 = REPO + "/.."
TEMPLATES = {
    "Normal": REPO + "/Templates/Normal56.mogrt",
    "Mixed": D9 + "/ReferenceMatchV5/Templates/EP9_V5_Mixed.mogrt",
    "Quote": D9 + "/ReferenceMatchV5/Templates/EP9_V5_Quote.mogrt",
    "Yellow": D9 + "/ReferenceMatchV5/Templates/EP9_V5_Yellow.mogrt",
    "Tag": D9 + "/ReferenceMatchV5/Templates/EP9_V5_Tag.mogrt",
    "Red": D9 + "/ReferenceMatchV4/Templates/EP9_V4_Red.mogrt",
    "Hand": D9 + "/ReferenceMatchV4/Templates/EP9_V4_Hand.mogrt",
    "Block": D9 + "/ReferenceMatchV4/Templates/EP9_V4_Block.mogrt",
    "Pastel": D9 + "/NameplatePanelV12/Templates/EP9_V12_Pastel.mogrt",
    "Brush": D9 + "/ReferenceMatchV5/Templates/EP9_V5_Brush.mogrt",
    "BrushV12": D9 + "/NameplatePanelV12/Templates/EP9_V12_Brush.mogrt",
}
# video tracks (0-based); each caption kind has its own track: a template import covers ~2 min of its track
V = {"cam": 0, "over": 1, "broll": 2, "panel": 3, "bar": 4, "name": 5, "role": 6, "dlg": 7, "qlet": 8, "qtxt": 9,
     "ptitle": 10, "item1": 11, "item2": 12, "item3": 13, "item4": 14, "note": 15, "emph": 16, "tag": 17,
     "end": 18, "logo": 19}
# audio: A1 voice (Adobe Podcast), A2/A3 sound effects (overlapping ones alternate), A4 music, A5 camera mic (muted)
NV, NA = 20, 5
A_VOICE, A_MUSIC, A_MIC = 0, 3, 4
WHITE, BLACK = [255, 255, 255], [0, 0, 0]
# 기획안9 caption values (records/current_sequence.json, where each caption rests after its entrance keys,
# and the ReferenceMatchV4/V5 plans for exact colours; the record's packed colours lose their low bits)
EMPH_Y = 0.46            # emphasis
TAG_Y = 0.34             # tag above it
EMPH_MAXW = 1740         # emphasis shrinks only past this width
D9_GREEN = [24, 99, 74]  # accent green of the bold emphasis
DLG_X = 0.57552          # dialogue centre, right of the name separator
# 기획안9's Lumetri on the one-shots (SpeakerAuditV8, as 기획안10), Lumetri property index -> value:
# 14 temperature, 16 saturation, 19 exposure, 20 contrast, 21 highlights, 22 shadows, 23 whites, 24 blacks.
# The full shot stays as shot. Exposure: per camera file from analysis/lumetri_exposure.json, else 기획안10's.
LUMETRI = {"F": {"14": 4, "16": 98, "19": 1.2, "20": 5, "21": -15, "22": 20, "23": 0, "24": 0},
           "M": {"14": 0, "16": 98, "19": 0.45, "20": 5, "21": -15, "22": 8, "23": 0, "24": 0}}
if SOLO:   # 13편: the Canon front (an A cam) takes 11·12편's A-cam look; the DJI is matched to it (wall 211/204/196 ->
    # the Canon's 236/230/237: brighter and cooler); exposures from calibrate_lumetri.py when it has run
    LUMETRI = {"F": dict(LUMETRI["M"], **{"19": 0.0}),
               "WIDE": {"14": -14, "15": 3, "16": 98, "19": 0.6, "20": 5, "21": -10, "22": 8, "23": 0, "24": 0, "41": 40}}
    # 2026-11-08 check at a front/side cut (frames 6693/6697): with exposure 0.35 the side wall was 214/209/211 against
    # the front's 226/220/226, so 0.6 and a touch cooler. "41" is Creative > Sharpen: the DJI's 6.5 Mbit/s HEVC is soft
    # once enlarged to 120 % (cams.MOTION; user "화질이 안좋아" at 130 %)

# 기획안9 entrance keys (records/current_sequence.json), one value per frame from the clip start:
# opacity, position offset (dx or dy, frame-normalised) and scale. Bars, names and dialogue have none.
OP3 = [0, 70.4, 96.3, 100]
OP5 = [0, 48.8, 78.4, 93.6, 99.2, 100]
OP6 = [0, 42.1, 70.4, 87.5, 96.3, 99.5, 100]
OP9 = [0, 29.8, 52.9, 70.4, 82.9, 91.2, 96.3, 98.9, 99.9, 100]
RISE = [0.05313, 0.03025, 0.01532, 0.00658, 0.00226, 0.0006, 0.00008, 0]          # Mixed, Block
GROW = [46, 47.95, 49.14, 49.74, 49.97, 50]
POP_DY = [0.0544, 0.01014, -0.00617, -0.0085, -0.00359, -0.00106, -0.00013, 0]     # Yellow, Red
POP_SC = [42, 48.51, 50.91, 51.25, 50.53, 50.16, 50.02, 50]
SOFT = [0.01852, 0.01391, 0.01014, 0.00712, 0.00477, 0.00301, 0.00174, 0.00089, 0.00038, 0.00011, 0.00001, 0]  # Hand, Quote
ITEM = [0.01481, 0.00857, 0.00439, 0.00185, 0.00055, 0.00007, 0]                  # panel items
TAG_DX = [-0.01042, -0.00533, -0.00225, -0.00067, -0.00008, 0]
BRUSH_DY = [-0.051, -0.01916, -0.00281, 0.00322, 0.00408, 0.00121, 0.00015, 0]   # calligraphy drops in
BRUSH_SC = [57.5, 52.82, 50.41, 49.53, 49.4, 49.82, 49.98, 50]
QBAR_DX = [-0.02917, -0.01954, -0.0123, -0.00712, -0.00365, -0.00154, -0.00046, -0.00006, 0]


def keys(vals):
    return [[f, v] for f, v in enumerate(vals)]


def dy(vals):
    return [[f, 0, v] for f, v in enumerate(vals)]


def dx(vals):
    return [[f, v, 0] for f, v in enumerate(vals)]


ANIM = {
    "Mixed": {"op": keys(OP3), "pos": dy(RISE), "sc": keys(GROW)},
    "Block": {"op": keys(OP3), "pos": dy(RISE), "sc": keys(GROW)},
    "Pastel": {"op": keys(OP3), "pos": [[0, 0, 0.016], [5, 0, 0]], "sc": keys(GROW)},
    "Yellow": {"op": [[0, 0], [1, 100]], "pos": dy(POP_DY), "sc": keys(POP_SC)},
    "Red": {"op": [[0, 0], [1, 100]], "pos": dy(POP_DY), "sc": keys(POP_SC)},
    "Hand": {"op": keys(OP9), "pos": dy(SOFT)},
    "Quote": {"op": keys(OP9), "pos": dy(SOFT)},
    "Tag": {"op": keys(OP3), "pos": dx(TAG_DX)},
    "Brush": {"op": [[0, 35], [1, 100]], "pos": dy(BRUSH_DY), "sc": keys(BRUSH_SC)},
    "BrushV12": {"op": [[0, 0], [2, 100]], "pos": [[0, 0, 0.016], [2, 0, 0.005], [5, 0, 0]], "sc": [[0, 48], [2, 50.8], [5, 50]]},
    "ptitle": {"op": keys(OP5)},
    "pitem": {"op": keys(OP5), "pos": dy(ITEM)},
    "qbar": {"op": keys(OP6), "pos": dx(QBAR_DX)},   # the bar PNG, Q and question text slide in together
}
# The PD's off-camera question in a one-speaker episode (a Q line with mute) is a dark card, not the bar (user
# 2026-11-08 on 13편: "피디 말 나오는 부분 있으면 짜르고 질문으로 대체해줘 … 까만색 화면에 불투명도 살짝 낮춰서"): a black
# still at QCARD_OP % over the shot with QCARD_FADE-frame fades (Premiere composites in linear light: at 80 % the shot
# only turns grey, at 95 % it reads as a black screen the shot shows through), Q (accent yellow) and the question in the
# middle of the frame, ending as the card fades out, and his voice left out.
QCARD_OP, QCARD_FADE = 95, 6
QCARD_DY = -0.36898   # the bar's text line (y 0.505, bottom of the frame) moved to the middle
QCARD_Q = [255, 245, 142]


def fr(t):
    return int(round(t * 25))


def db(level):
    """Premiere's clip Level property: dB = 20 log10(v) + 15."""
    return round(10 ** ((level - 15) / 20), 6)


def fit(text, font, em, maxw):
    w = fonts.width(text, font, em)
    return (em * maxw / w if w > maxw else em), min(w, maxw)


def dump(name, obj):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def cap(vt, tpl, f0, f1, name, text, font, size, **kw):
    r = {"vt": vt, "tpl": tpl, "f0": f0, "f1": f1, "name": name, "t": text, "font": font, "size": round(size, 1),
         "base": WHITE, "sw": 0, "ha": 2, "slant": 0, "so": 0, "sd": 3, "sb": 4, "scale": 50}
    r.update(kw)
    return r


def stereo(src, dst):
    """A two-channel copy of a mono WAV (the voice then plays like the camera's own stereo track)."""
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return dst
    with wave.open(src, "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2, src
        rate, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), np.int16)
    tmp = dst + ".part"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.repeat(x, 2).tobytes())
    os.replace(tmp, dst)
    return dst


def main():
    copy_assets = "--copy" in sys.argv
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    total = plan["lines"][-1]["t1"] + rp.END_THANKS + rp.END_LOGO
    last = plan["islands"][-1]
    last["src1"] += total - last["t1"]
    last["t1"] = round(total, 4)
    plan["duration"] = total
    lines = plan["lines"]
    t_last = lines[-1]["t1"]

    # ---------- assets next to the project
    gfx = {"q": {}, "panel": []}
    for ln in lines:
        if ln["k"] == "Q" and ln["bar"] not in gfx["q"]:
            png = os.path.join(W, "work", "gfx", f"q_{len(gfx['q']):02d}.png")
            cx, cy, q_cx = rp.make_qbar(ln["bar"], png)
            gfx["q"][ln["bar"]] = {"png": png, "cx": cx, "cy": cy, "q_cx": q_cx}
    for i, p in enumerate(plan["panels"]):
        side = rp.panel_side(p)   # a mirrored panel gets its own file: never rewrite a still Premiere has open
        png = os.path.join(W, "work", "gfx", f"panel_{i:02d}" + ("_L" if side == "L" else "") + ".png")
        cx, cy = rp.make_panel(p["title"], png, side)
        gfx["panel"].append({"png": png, "cx": cx, "cy": cy})
    copies = {REPO + "/StyleV2/" + f: ADIR + "/gfx/" + f for f in rp.BAR_PNG.values()}   # PNG bars, to swap back
    copies[REPO + "/클라이언트_승인로고_엔딩.png"] = ADIR + "/gfx/ending_logo.png"
    if any(ln["k"] == "Q" and ln.get("mute") for ln in lines):   # the dark question card
        black = os.path.join(W, "work", "gfx", "q_dim_black.png")
        if not os.path.exists(black):
            rp.save_png(np.dstack([np.zeros((1080, 1920, 3), np.uint8), np.full((1080, 1920), 255, np.uint8)]), black)
        copies[black] = ADIR + "/gfx/q_dim_black.png"
    copies[D9 + "/EndingMusicV15/warm_flash.png"] = ADIR + "/gfx/warm_flash.png"
    copies[REPO + "/BGM/MP_여유롭게 만나.mp3"] = ADIR + "/BGM/MP_여유롭게 만나.mp3"
    for g in list(gfx["q"].values()) + gfx["panel"]:
        copies[g["png"]] = ADIR + "/gfx/" + os.path.basename(g["png"])
    for b in plan["broll"]:
        copies[os.path.join(W, "work", "broll", b["file"])] = ADIR + "/Higgsfield/" + b["file"]
    for f in os.listdir(rp.SFX_CLEAN):   # clean 48 kHz effects (make_sfx_clean.py): the reference ones crackled
        if f.startswith("SHOW_SFX_"):
            copies[os.path.join(rp.SFX_CLEAN, f)] = ADIR + "/SFX/" + f
    mics = sorted({cams.mic_for(isl["src0"])[0] for isl in plan["islands"]})
    voice_wav = {k: ADIR + f"/Voice/{k}_voice_AdobePodcast.wav" for k in mics}
    tpl = {k: TDIR + "/" + os.path.basename(os.path.normpath(p)) for k, p in TEMPLATES.items()}
    bar_tpl = {spk: TDIR + f"/SHOW_Bar_{spk}" + ("_v2" if NEW else "") + ".mogrt" for spk in ("F", "M")}
    if copy_assets:
        for k in mics:
            enh = os.path.join(W, "work", "audio48", k + "_enhanced.wav")
            if not os.path.exists(enh):
                raise SystemExit(f"no {enh}: run enhance_import.py first")
            copies[stereo(enh, os.path.join(W, "work", "audio48", k + "_enhanced_stereo.wav"))] = voice_wav[k]
        for sub in ("", "/gfx", "/SFX", "/BGM", "/Higgsfield", "/Voice"):
            os.makedirs(ADIR + sub, exist_ok=True)
        os.makedirs(TDIR, exist_ok=True)
        for a, b in copies.items():
            if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):   # never rewrite a file Premiere has open
                shutil.copy2(a, b)
        for k, p in TEMPLATES.items():
            if not os.path.exists(tpl[k]):
                shutil.copy2(os.path.normpath(p), tpl[k])
        for spk, path in bar_tpl.items():
            v2 = f"{cams.DRIVE}/client/기획안12/편집/Templates/" + os.path.basename(path)
            if NEW and not os.path.exists(path) and os.path.exists(v2):   # 11·12편's v2 bar (replace_bars.py)
                shutil.copy2(v2, path)
            if not os.path.exists(path):   # a fixed id: Premiere caches a template by its id
                make_bar_mogrt.build(spk, out_name=path, capsule=str(uuid.uuid5(uuid.NAMESPACE_URL, "ep11-bar-v5-" + spk)))
    else:
        print(f"assets not copied ({len(copies) + len(mics)} files, {len(TEMPLATES) + 2} templates): run with --copy")

    # ---------- step 2: cameras (V1 one-shots, V2 full shots / panel layouts, the speaker one-shot under V2).
    # Clips come from the video-only / audio-only subclips of step01b: placing an A/V item drags its other
    # half onto the same-numbered track and overwrites what is there.
    # a panel ends where the next one comes in (the preview showed both for those frames; Premiere would cut it anyway)
    panel_end = [min(fr(p["t1"]), fr(q["t0"] - rp.LEAD)) for p, q in zip(plan["panels"], plan["panels"][1:])]
    panel_end += [fr(p["t1"]) for p in plan["panels"][len(panel_end):]]
    segs = rp.camera_segments(plan)
    ps = rp.pieces(dict(plan, broll=[]), segs, 0, total)
    rows = []
    for p in ps:
        key, s = cams.source_for(p["mode"], p["T"])
        sc, px, py = p["motion"] if p.get("motion") else cams.motion_at(p["mode"], p["T"])   # 17편: per-file framing
        track = V["cam"] if p["mode"] in ("M", "F", "F2", "FW", "M2", "MW") else V["over"]
        rows.append({"src": key + "_영상", "in": round(s, 4), "f0": p["f0"], "n": p["n"],
                     "tr": track, "sc": sc, "x": px, "y": py, "name": f"CAM_{p['mode']}_{p['f0']}"})
        if track == V["over"]:
            spk = "F" if SOLO else (p["mode"][-1] if p["mode"].startswith("PIP") else max(
                (x for x in lines if x["t0"] - rp.LEAD <= p["f0"] / 25 + 0.01), key=lambda x: x["t0"])["spk"])
            key2, s2 = cams.source_for(spk, p["T"])
            sc2, px2, py2 = cams.motion_at(spk, p["T"])
            rows.append({"src": key2 + "_영상", "in": round(s2, 4), "f0": p["f0"],
                         "n": p["n"], "tr": V["cam"], "sc": sc2, "x": px2, "y": py2, "name": f"CAM_{spk}_{p['f0']}u"})
    # a panel's speaker window (V2) covers the panel exactly: the pieces snap to voice cuts and the panel does not, and
    # in between the one-shot on V1 would show behind the panel with the speaker's face hidden. Panels that follow each
    # other share one stretch of windows (fitting the second alone would cut the first one's window short).
    spans = []
    for i, p in enumerate(plan["panels"]):
        a, b = fr(p["t0"] - rp.LEAD), panel_end[i]
        if spans and a <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    for a, b in spans:
        win = sorted((r for r in rows if r["tr"] == V["over"] and r["f0"] < b and r["f0"] + r["n"] > a),
                     key=lambda r: r["f0"])
        first, last_w = win[0], win[-1]
        if first["f0"] > a:
            assert not any(r["tr"] == V["over"] and r["f0"] < first["f0"] and r["f0"] + r["n"] > a for r in rows)
        d = first["f0"] - a
        first.update({"f0": a, "n": first["n"] + d, "in": round(first["in"] - d / 25, 4)})
        last_w["n"] = b - last_w["f0"]
    rows.sort(key=lambda r: (r["tr"], r["f0"]))
    cam_rows = rows
    used = sorted({r["src"][:-3] for r in cam_rows} | set(mics), key=lambda k: list(cams.FILES).index(k))
    media = [{"key": k, "path": os.path.join(cams.SRC, cams.FILES[k][0]), "audio": k in mics} for k in used]
    dump("step01b_subclips", {"proj": PROJ, "seq": SEQ, "media": media})
    dump("step02_cameras", {"proj": PROJ, "seq": SEQ, "rows": rows})

    # 기획안9 EndingMusicV15: spin + blur + warm white flash on the cuts the spec marks (trans) from a one-shot into a
    # full-shot question, at the frames the preview renderer finds
    trans = []
    for c in rp.transitions(plan, ps):
        out = [r for r in cam_rows if r["tr"] == V["cam"] and r["f0"] + r["n"] == c and not r["name"].endswith("u")]
        inn = [r for r in cam_rows if r["tr"] == V["over"] and r["f0"] == c]
        if not (out and inn):
            raise SystemExit(f"transition at frame {c}: no one-shot ending or full shot starting there")
        trans.append({"cut": c, "out": {"tr": V["cam"], "name": out[0]["name"], "scale": out[0]["sc"]},
                      "in": {"tr": V["over"], "name": inn[0]["name"], "scale": inn[0]["sc"]}})
    dump("step09_transitions", {"proj": PROJ, "seq": SEQ, "flash": ADIR + "/gfx/warm_flash.png", "tr_flash": V["broll"],
                                "rows": trans})
    exp_path = os.path.join(W, "analysis", "lumetri_exposure.json")
    exposure = json.load(open(exp_path, encoding="utf-8")) if os.path.exists(exp_path) else {}
    lum = {}
    for k in used:
        spk = next((m for m in ("M", "F", "WIDE") if m in cams.CAMS and m in LUMETRI and k in cams.CAMS[m]), None)
        if spk:
            lum[cams.FILES[k][0]] = dict(LUMETRI[spk], **({"19": exposure[k]} if k in exposure else {}))
    dump("lumetri", {"proj": PROJ, "seq": SEQ, "cams": lum, "exposure_from": exp_path if exposure else "기획안10"})

    # ---------- step 3: the voice on A1 (Adobe Podcast) and the camera mic on A5 (muted), one clip per speech island;
    # the last one stops END_TAIL after the last word with a fade (a crew voice follows), one key per frame since
    # Premiere eases level keys in dB and the preview fades the amplitude
    hold, fade = getattr(cams, "END_TAIL", (0.35, 0.3))
    end_word = lines[-1]["T1"] + hold
    rows = []
    for i, isl in enumerate(plan["islands"]):
        key, off = cams.mic_for(isl["src0"])
        src1, lv = isl["src1"], None
        if i == len(plan["islands"]) - 1 and end_word < src1:
            src1 = min(src1, end_word + fade)
            t, nk = end_word - isl["src0"], max(2, fr(fade))
            lv = [[round(t + (src1 - end_word) * j / nk, 4), db(20 * math.log10(1 - j / nk)) if j < nk else 0]
                  for j in range(nk + 1)]
        base = {"in": round(isl["src0"] - off, 4), "f0": isl["f0"], "n": int(round((src1 - isl["src0"]) * 25))}
        if lv:
            base["keys"] = lv
        muted = any(ln["k"] == "Q" and ln.get("mute") and ln["T0"] - 0.3 <= isl["T0"] and isl["T1"] <= ln["T1"] + 0.3
                    for ln in lines)
        if muted:   # the PD's off-camera question: the dark card shows it and his voice is left out (QCARD_OP)
            continue
        rows.append(dict(base, path=voice_wav[key], tr=A_VOICE, name=f"VOICE_{i:03d}" + ("_PD" if muted else "")))
        rows.append(dict(base, src=key + "_음성", tr=A_MIC, name=f"MIC_{i:03d}"))
    rows.sort(key=lambda r: (r["tr"], r["f0"]))
    dump("step03_voice", {"proj": PROJ, "seq": SEQ, "na": NA, "mute": [A_MIC], "rows": rows})
    # read-back of the camera and voice source points (check_in.jsx writes work/check_in.json)
    dump("check_in", {"proj": PROJ, "seq": SEQ, "rows": cam_rows + [dict(r, a=True) for r in rows],
                      "out": unicodedata.normalize("NFC", os.path.join(W, "work", "check_in.json"))})
    dump("census", {"proj": PROJ, "seq": SEQ, "out": unicodedata.normalize("NFC", os.path.join(W, "work", "census.json"))})

    # ---------- caption bars (V5, the bar template), Q bars (V5), panels (V4), photos (V3), logo (V20)
    # the last "감사합니다." is said once on screen: the ending line comes in with it (one utterance, one caption)
    thanks = lines[-1] if lines[-1]["k"] == "L" and re.sub(r"[^가-힣]", "", lines[-1]["text"]) == "감사합니다" else None
    q_starts = sorted(ln["t0"] - rp.LEAD for ln in lines if ln["k"] == "Q")
    p_starts = sorted(p["t0"] - rp.LEAD for p in plan["panels"])

    def upto_q(a, b):
        """A question bar covers the caption bar (as in the preview): bar, name and line end where it starts."""
        return min([b] + [q for q in q_starts if a < q < b])

    def upto_panel(a, b):
        """An emphasis ends where a panel's title comes in (the caption bar stays under the panel)."""
        return min([b] + [q for q in p_starts if a < q < b])
    # caption bars: one per stretch of a speaker's normal captions; 기획안9 keeps the full bar during panels too
    normal = [ln for ln in lines if ln["k"] in ("L", "W") and ln is not thanks]
    bars = []
    for ln in normal:
        if bars and bars[-1][2] == ln["spk"] and ln["show0"] - bars[-1][1] < 0.05:
            bars[-1][1] = ln["show1"]
        else:
            bars.append([ln["show0"], ln["show1"], ln["spk"]])
    bars = [(fr(a), fr(upto_q(a, b)), spk) for a, b, spk in bars]
    stills = []
    for f0, f1, spk in bars:   # templates first, in time order: an import covers the next 5 s of its track
        stills.append({"tpl": bar_tpl[spk], "f0": f0, "n": f1 - f0, "tr": V["bar"], "name": f"BAR_{spk}_{f0}"})
    for k, ln in enumerate(lines):
        if ln["k"] == "Q":
            a, b = (fr(t) for t in rp.q_span(plan, k))
            if ln.get("mute"):
                n = b - a
                stills.append({"png": ADIR + "/gfx/q_dim_black.png", "f0": a, "n": n, "tr": V["panel"], "name": f"QDIM_{a}",
                               "anim": {"op": [[0, 0], [QCARD_FADE, QCARD_OP], [n - QCARD_FADE, QCARD_OP], [n, 0]]}})
                continue
            png = ADIR + "/gfx/" + os.path.basename(gfx["q"][ln["bar"]]["png"])
            stills.append({"png": png, "f0": a, "n": b - a, "tr": V["bar"], "name": f"QBAR_{a}", "anim": ANIM["qbar"]})
    for i, p in enumerate(plan["panels"]):
        a, b = fr(p["t0"] - rp.LEAD), panel_end[i]
        stills.append({"png": ADIR + "/gfx/" + os.path.basename(gfx["panel"][i]["png"]), "f0": a, "n": b - a,
                       "tr": V["panel"], "name": f"PANEL_{i}"})
    # photo frames snapped like the preview; a photo fades in or out only where the shot under it stays the same
    ps_br = rp.pieces(copy.deepcopy(plan) | {"broll": plan["broll"]}, segs, 0, total)
    for k, b in enumerate(plan["broll"]):
        under = [p for p in ps_br if p.get("broll") and p["broll"][0] == k]
        stills.append({"png": ADIR + "/Higgsfield/" + b["file"], "f0": b["f0"], "n": b["f1"] - b["f0"], "tr": V["broll"],
                       "name": f"HF_{k + 1:02d}", "broll": True, "fin": not under[0]["broll"][4],
                       "fout": not under[-1]["broll"][5]})
    stills.append({"png": ADIR + "/gfx/ending_logo.png", "f0": fr(total - rp.END_LOGO), "n": fr(rp.END_LOGO),
                   "tr": V["logo"], "name": "ENDING_LOGO", "logo": True})
    stills.sort(key=lambda r: (r["tr"], "tpl" not in r, r["f0"]))
    dump("step04_stills", {"proj": PROJ, "seq": SEQ, "rows": stills})

    # ---------- captions (editable 기획안9 templates)
    caps = []
    names = plan["names"]
    for f0, f1, spk in bars:
        nm, job = names[spk]
        jx = (rp.NAME_X + fonts.width(nm, "NanumSquareEB", 40) + 12) / 1920
        caps.append(cap(V["name"], tpl["Normal"], f0, f1, f"NAME_{f0}", nm, "NanumSquareEB", 80,
                        ha=1, x=rp.NAME_X / 1920, y=0.485))
        caps.append(cap(V["role"], tpl["Normal"], f0, f1, f"ROLE_{f0}", job, "NanumSquareB", 60,
                        ha=1, x=round(jx, 5), y=0.484))
    for ln in normal:
        a, b = ln["show0"], ln["show1"]
        if NEW:
            em, _ = fit(ln["text"], "NanumSquareB", DLG_SIZE / 2, rp.CAP_MAXW)
            kw = {"acc": ln["acc"], "accc": ACCENT} if ln.get("acc") else {}
            caps.append(cap(V["dlg"], tpl["Normal"], fr(a), fr(upto_q(a, b)), f"DLG_{fr(a)}", ln["text"], "NanumSquareB",
                            em * 2, x=DLG_X, y=0.485, **kw))
            continue
        em, _ = fit(ln["text"], "NanumSquareB", 40, rp.CAP_MAXW)
        caps.append(cap(V["dlg"], tpl["Normal"], fr(a), fr(upto_q(a, b)), f"DLG_{fr(a)}", ln["text"], "NanumSquareB",
                        em * 2, x=DLG_X, y=0.485))
    for k, ln in enumerate(lines):
        if ln["k"] != "Q":
            continue
        g = gfx["q"][ln["bar"]]
        a, b = (fr(t) for t in rp.q_span(plan, k))
        qx, tx, dy, qc = g["q_cx"], g["cx"], 0, [23, 52, 28]
        if ln.get("mute"):   # on the dark card: the Q and the question centred as one line, Q in the accent yellow
            left = qx - fonts.width("Q", "SBAggroB", 117.5) / 2
            right = tx + fonts.width(ln["bar"], "Paperlogy-9Black", 93) / 2
            shift = 960 - (left + right) / 2
            qx, tx, dy, qc, b = qx + shift, tx + shift, QCARD_DY, QCARD_Q, b - QCARD_FADE
        caps.append(cap(V["qlet"], tpl["Normal"], a, b, f"Q_{a}", "Q", "SBAggroB", 235, base=qc,
                        x=round(qx / 1920, 5), y=round(0.51 + dy, 5), anim=ANIM["qbar"]))
        caps.append(cap(V["qtxt"], tpl["Normal"], a, b, f"QTXT_{a}", ln["bar"], "Paperlogy-9Black", 186,
                        acc=ln.get("acc") or "", accc=[255, 245, 142], sw=5, sc=[5, 19, 5],
                        x=round(tx / 1920, 5), y=round(0.505 + dy, 5), anim=ANIM["qbar"]))
    for i, p in enumerate(plan["panels"]):
        a, b = fr(p["t0"] - rp.LEAD), panel_end[i]
        px = round(gfx["panel"][i]["cx"] / 1920, 6)   # 0.728125 on the right-hand paper, 0.271875 on a mirrored one
        caps.append(cap(V["ptitle"], tpl["Normal"], a, b, f"PTITLE_{i}", p["title"], "SBAggroB", 132, x=px, y=-0.218,
                        anim=ANIM["ptitle"]))
        # 17편: five rows at 0.122 put the fifth under the dialogue bar; 0.1074 (116 px) as in render_preview
        step = 0.145 if len(p["items"]) <= 3 else (0.122 if len(p["items"]) == 4 else 0.1074)
        for j, it in enumerate(p["items"]):
            em, _ = fit(it["text"], "Paperlogy-9Black", 55, 1000)
            caps.append(cap(V["item1"] + j, tpl["Normal"], fr(it["t0"]), b, f"PITEM_{i}_{j}", it["text"], "Paperlogy-9Black",
                            em * 2, base=[32, 70, 44], x=px, y=round(-0.04 + step * j, 4), anim=ANIM["pitem"]))
        if p.get("note"):
            caps.append(cap(V["note"], tpl["Normal"], a, b, f"PNOTE_{i}", p["note"], "NanumSquareB", 36,
                            base=[83, 96, 86], x=px, y=0.352, anim=ANIM["ptitle"]))
    # emphasis: 기획안9 template values, one line at a time ('||': white calligraphy, then black calligraphy)
    yellow = ("Yellow", {"font": "Freesentation-9Black", "size": 260, "base": [255, 231, 82], "sw": 10, "so": 100, "sd": 5,
                         "sb": 0})
    style = {
        "hl": ("Mixed", {"size": 228, "accc": D9_GREEN, "sw": 9, "so": 70, "sd": 5, "sb": 4}),
        "title": ("Mixed", {"size": 228, "sw": 9, "so": 70, "sd": 5, "sb": 4}),
        "mixed": ("Mixed", {"size": 228, "accc": D9_GREEN, "sw": 9, "so": 70, "sd": 5, "sb": 4}),
        "pastel": ("Pastel", {"size": 230, "base": [174, 231, 160], "accc": [255, 174, 198], "sw": 8, "so": 85, "sd": 4,
                              "sb": 0}),
        "num": yellow,
        "yellow": yellow,
        "bq": ("Brush", {"font": "ChosunCentennial", "size": 238, "base": BLACK, "accc": D9_GREEN, "sc": WHITE, "sw": 20,
                         "so": 70, "sd": 5, "sb": 0}),
        "beq": ("BrushV12", {"font": "ChosunCentennial", "size": 220, "base": BLACK, "accc": D9_GREEN, "sc": WHITE, "sw": 20,
                             "so": 70, "sd": 5, "sb": 0}),
        "brushw": ("Brush", {"font": "ChosunCentennial", "size": 208, "base": WHITE, "accc": D9_GREEN, "sc": BLACK, "sw": 8,
                             "so": 70, "sd": 5, "sb": 0}),
        "brushb": ("BrushV12", {"font": "ChosunCentennial", "size": 208, "base": BLACK, "accc": D9_GREEN, "sc": WHITE,
                                "sw": 20, "so": 70, "sd": 5, "sb": 0}),
        "red": ("Red", {"font": "SBAggroB", "size": 222, "sc": WHITE, "sw": 9, "slant": 7, "so": 100, "sd": 10, "sb": 1}),
        "quote": ("Quote", {"font": "GyeonggiBatangB", "size": 214, "sw": 8, "slant": 7, "so": 85, "sd": 6, "sb": 12}),
        "brush": ("Hand", {"font": "NanumBrush", "size": 324, "sc": [90, 57, 19], "sw": 10, "so": 60, "sd": 2, "sb": 1,
                           "bold": True}),
    }
    for ln in lines:
        if ln["k"] != "E":
            continue
        t0 = ln["show0"]
        t1 = upto_panel(t0, upto_q(t0, ln["show1"]))
        text = ln["text"]
        two = "||" in text
        parts = text.replace("||", "|").split("|")
        wts = [max(1, len(x)) for x in parts]
        # a part comes in with its words when the spec says where (E(..., at=)), else by its length
        if ln.get("part_t") and len(ln["part_t"]) == len(parts) - 1:
            bounds = [t0] + [min(max(x, t0), t1) for x in ln["part_t"]] + [t1]
        else:
            bounds = [t0]
            for wt in wts:
                bounds.append(bounds[-1] + (t1 - t0) * wt / sum(wts))
        for j, part in enumerate(parts):
            st = ("brushw" if j == 0 else "brushb") if two else ln["style"]
            tk, kw = style[st]
            kw = dict(kw)
            font = kw.pop("font", "Paperlogy-9Black")
            size = kw.pop("size", 230)
            y, tag_dx, tag_dy = EMPH_Y, 0, 0
            if tk == "Yellow":   # 기획안9 sets the yellow lines lower (short ones larger and lower) and nudges their tag
                short = len(part.replace(" ", "")) <= 5
                size, y, tag_dx, tag_dy = (292 if short else size), EMPH_Y + (30 if short else 17) / 1080, 8, 6 / 1080
            em, w = fit(part, font, size / 2, EMPH_MAXW)
            acc = "|".join(a for a in (ln.get("acc") or "").split("|") if a and a in part) if "accc" in kw else ""
            f0, f1 = fr(bounds[j]), fr(bounds[j + 1])
            if f1 <= f0:
                continue
            caps.append(cap(V["emph"], tpl[tk], f0, f1, f"EMPH_{f0}", part, font, em * 2, acc=acc,
                            sc=kw.pop("sc", BLACK), x=0.5, y=round(y, 4), anim=ANIM[tk], **kw))
            if j == 0 and ln.get("tag"):
                # tag box takes the accent colour: white text on black, or black on cream above pastel lines.
                # Its left edge meets the emphasis's (template tracking -8 per mille narrows the text).
                left = (1920 - (w - len(part) * em * 0.008)) / 2
                cream = tk == "Pastel"
                caps.append(cap(V["tag"], tpl["Tag"], f0, f1, f"TAG_{f0}", ln["tag"], "NanumSquareEB", 84,
                                base=BLACK if cream else WHITE, accc=[238, 238, 203] if cream else BLACK, sd=0, sb=0, ha=1,
                                x=round(max(0.07, (left + tag_dx) / 1920), 5), y=round(TAG_Y + tag_dy, 4),
                                anim=ANIM["Tag"]))
    e0, e1 = fr(thanks["show0"] if thanks else t_last + 0.3), fr(t_last + rp.END_THANKS)
    n_end = e1 - e0
    caps.append(cap(V["end"], tpl["Hand"], e0, e1, "END_THANKS",
                    "시청해 주셔서 감사합니다!", "NanumBrush", 324, base=[255, 252, 238], sc=[104, 75, 13], sw=7,
                    so=65, sd=0, sb=2, bold=True, x=0.5, y=0.42,
                    anim={"op": [[0, 0], [5, 100], [n_end - 4, 100], [n_end, 0]]}))
    caps.sort(key=lambda r: (r["vt"], r["f0"]))
    seen = set()
    for r in caps:
        if (r["vt"], r["name"]) in seen:
            raise SystemExit(f"two captions named {r['name']} on V{r['vt'] + 1}")
        seen.add((r["vt"], r["name"]))
    dump("step05_captions", {"proj": PROJ, "seq": SEQ, "rows": caps})
    dump("sync_ends", {"proj": PROJ, "seq": SEQ, "rows": [{"tr": r["tr"], "name": r["name"], "f1": r["f0"] + r["n"]} for r in stills]
                       + [{"tr": r["vt"], "name": r["name"], "f1": r["f1"]} for r in caps]})
    # re-apply the entrance keys to clips already on the timeline (caption() and step04 add them on a fresh build)
    dump("step07_anim", {"proj": PROJ, "seq": SEQ, "rows": [
        {"tr": r["tr"], "name": r["name"], "anim": r["anim"]} for r in stills if r.get("anim")] + [
        {"tr": r["vt"], "name": r["name"], "anim": r["anim"], "x": r["x"], "y": r["y"], "scale": r["scale"]}
        for r in caps if r.get("anim")]})

    # ---------- step 6: sound effects (A2/A3) and music (A4), levels and times as the preview mix
    sfx = []
    style_sfx = {"title": ("SHOW_SFX_sparkle.wav", -10), "pastel": ("SHOW_SFX_sparkle.wav", -11),
                 "num": ("SHOW_SFX_pop.wav", -13), "yellow": ("SHOW_SFX_pop.wav", -13),
                 "bq": ("SHOW_SFX_brush.wav", -11), "beq": ("SHOW_SFX_brush.wav", -11), "two": ("SHOW_SFX_brush.wav", -11),
                 "red": ("SHOW_SFX_alert.wav", -11), "brush": ("SHOW_SFX_brush2.wav", -10)}
    for k, ln in enumerate(lines):
        if ln["k"] == "E" and ln["style"] in style_sfx:
            nm, lv = style_sfx[ln["style"]]
            sfx.append({"path": ADIR + "/SFX/" + nm, "f0": fr(ln["t0"]), "lv": db(lv)})
        elif ln["k"] == "Q":
            sfx.append({"path": ADIR + "/SFX/SHOW_SFX_question.wav", "f0": fr(rp.q_span(plan, k)[0]), "lv": db(-13)})
    for t in trans:   # whoosh with the spin, from the flash's first frame
        sfx.append({"path": ADIR + "/SFX/SHOW_SFX_whoosh.wav", "f0": t["cut"] - 6, "lv": db(-15)})
    for p in plan["panels"]:
        sfx.append({"path": ADIR + "/SFX/SHOW_SFX_whoosh.wav", "f0": fr(p["t0"] - rp.LEAD), "lv": db(-15)})
        for it in p["items"]:
            sfx.append({"path": ADIR + "/SFX/SHOW_SFX_pop.wav", "f0": fr(it["t0"]), "lv": db(-14)})
    sfx.sort(key=lambda r: r["f0"])
    ends = {1: 0, 2: 0}
    for i, r in enumerate(sfx):
        nm = os.path.basename(r["path"])   # read from the source folders (the preview's rule): the copy may not exist yet
        src = os.path.join(rp.SFX_CLEAN, nm)
        with wave.open(src) as w:
            dur_f = w.getnframes() * 25 / w.getframerate()
        r["n"] = max(1, int(dur_f))                # whole frames inside the file (an audio clip cannot run past it)
        r["tr"] = 1 if r["f0"] >= ends[1] else 2   # the preview adds overlapping effects; one track would cut them
        if r["f0"] < ends[r["tr"]]:
            raise SystemExit(f"three sound effects overlap at frame {r['f0']}")
        ends[r["tr"]] = r["f0"] + dur_f
        r["name"] = f"SFX_{i:03d}"
    # music on A4, looped like the preview: fade in 1 s, -27 dB under speech, up to -14 dB over 1.5 s after
    # the last line, fade out over the last 1.5 s. Each loop gets the keys that fall inside it.
    bgm = ADIR + "/BGM/MP_여유롭게 만나.mp3"
    loop_f = int(rp.wav_read(os.path.join(W, "work", "audio48", "bgm.wav")).shape[0] / rp.SR * 25)
    t_end = fr(total) / 25
    pts = [(0, None), (1.0, -27), (t_last, -27), (t_last + 1.5, -14), (t_end - 1.5, -14), (t_end, None)]   # None: silent

    def env(t):
        for (a, va), (b, vb) in zip(pts, pts[1:]):
            if a <= t <= b:
                la, lb = (10 ** (v / 20) if v is not None else 0 for v in (va, vb))
                amp = la + (lb - la) * (t - a) / (b - a)
                return 20 * math.log10(amp) if amp > 0 else None
        return None
    music = []
    for k, f0 in enumerate(range(0, fr(total), loop_f)):
        n = min(loop_f, fr(total) - f0)
        a, b = f0 / 25, (f0 + n) / 25
        inside = [t for t, _ in pts if a < t < b]
        # the preview ramps amplitude linearly but Premiere interpolates level keys in dB: key every 0.1 s on ramps
        ramps = [t / 10 for t in range(int(a * 10) + 1, int(b * 10))
                 if any(p < t / 10 < q and u != w for (p, u), (q, w) in zip(pts, pts[1:]))]
        kk = [[round(t - a, 4), env(t)] for t in sorted(set([a, b] + inside + ramps))] if inside else []
        row = {"f0": f0, "n": n, "name": f"BGM_{k}"}
        if kk:
            row["keys"] = [[t, db(v) if v is not None else 0] for t, v in kk]
        else:
            row["lv"] = db(env(a))
        music.append(row)
    dump("step06_audio", {"proj": PROJ, "seq": SEQ, "na": NA, "rows": sfx, "bgm": bgm, "bgm_tr": A_MUSIC, "music": music})

    # ---------- step 1: imports, sequence, tracks
    dump("step01_setup", {"proj": PROJ, "seq": SEQ, "preset": PRESET, "nv": NV, "na": NA, "bins": {
        "원본": [m["path"] for m in media],
        "그래픽": sorted(set(v for v in copies.values() if v.startswith(ADIR + "/gfx/"))),
        "설명사진": sorted(set(v for v in copies.values() if v.startswith(ADIR + "/Higgsfield/"))),
        "음향": sorted(set(v for v in copies.values() if v.endswith((".wav", ".mp3")) and "/Voice/" not in v)),
        "목소리": sorted(voice_wav.values()),
    }})
    print(f"{cams.EP}: {PROJ} / {SEQ}, {fr(total)} frames; cameras {len(cam_rows)}, voice {len(plan['islands'])} (+ mic), "
          f"stills {len(stills)} (bars {len(bars)}), captions {len(caps)}, sfx {len(sfx)}, music {len(music)}, "
          f"transitions {len(trans)}, lumetri {sorted(lum)}")


if __name__ == "__main__":
    main()
