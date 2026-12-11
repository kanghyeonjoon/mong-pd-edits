"""Camera sources, sync offsets and Premiere-style Motion (scale %, position) for 기획안17.

원장A(클라이언트 병원) + 원장B, 겨울철 항암 치료·열 편. Recorded 2026-12-04 16:03-16:36 into
`기획안 17`; 18편 was recorded right after (16:37-16:56) into the same folder.
Same set-up as 16편: the Canon A cam is 원장A's one-shot and the main mic (both voices; its two channels are the same
mic and clip at 0 dBFS, so the voice goes through Adobe Podcast), the 1S7A camera is 원장B's one-shot, the DJI is
a full shot of both and is not used (user 2026-12-08 "화면을 왜 dji로 잡아. 캐논으로 잡아야지").
The Canon clips of that day were still on the LEXAR card on 12-08 (the ones first copied into `기획안 17`,
C444-C448, are a 12-06 recording of something else); C439-C443 were copied into `기획안 17` on 12-08:
C439 = warm-up before the take (not used), C440 + C441 = 17편, C442 + C443 = 18편.
Between the 1S7A's two files (T 1301-1800) there is a break: the Canon (C440) ran on to T 1629 with no 1S7A.
"""
import os

EP = "기획안17"
FOOTAGE = "client/기획안 17"


def _volume_with(rel):
    import glob
    for v in sorted(glob.glob("/Volumes/*")):
        if os.path.isdir(os.path.join(v, rel)):
            return v
    return "/Volumes/Untitled"


DRIVE = _volume_with(FOOTAGE)
SRC = DRIVE + "/" + FOOTAGE

# T (1S7A0749 seconds; 1S7A0750 placed at +1800, its real gap is about 8 min) = source seconds + offset
# (analysis/sync_0749_A439-440.json: 0749 = C440 + 108.134, drift under 10 ms over 20 min;
#  analysis/sync_0750_A441.json: 0750 = C441 - 20.911)
FILES = {
    "S0749": ("1S7A0749.MP4", 0.0, 1301.40),
    "S0750": ("1S7A0750.MP4", 1800.0, 170.97),
    "A440": ("A_0004C440A261204_160454X2_CANON.MP4", 108.134, 1521.15),
    "A441": ("A_0004C441A261204_1632387H_CANON.MP4", 1779.089, 187.67),
}
# camera of each mode (a mode takes the first file that has footage at T): M = 원장A (Canon), F = 원장B (1S7A);
# M2 / F2 = the same pushed in, MW / FW = the same at a wider framing; PIP_M / PIP_F = a panel's speaker window
CAMS = {"M": ["A440", "A441"], "M2": ["A440", "A441"], "MW": ["A440", "A441"],
        "F": ["S0749", "S0750"], "F2": ["S0749", "S0750"], "FW": ["S0749", "S0750"]}
MIC = ["A440", "A441"]   # main mic: dialogue audio and the speech detector

# 16편's framings (same room, same cameras) set where a head lands in the output; each file (or period) here is placed
# from where the head sits in it (hair-blob track every 2 s, 2026-12-08, scratchpad ep17/track/*.json):
#   1S7A0749 face x 0.525 / hair top 0.326 all through; 1S7A0750 (after the break) 0.575 / 0.289
#   Canon C440 0.495 / 0.120 until T 437, then the camera was turned during the crew break (T 437-439): 0.408 / 0.123,
#   the same in C441. 16편 (same measure): 1S7A0738 0.45 / 0.333, Canon C413 0.468 / 0.23.
# The Canon was zoomed out about 1.3x against 16편 (head 0.094 wide vs 0.123), so 원장A's framings are pushed in more
# than 16편's 원장C (135/165/112 %) to keep him about the same size: 150 / 175 / 125 %.
# PIP_F: 16편 had (140, 0.16, 0.1382); 17편 has a red logo cup on the desk right of 원장B all through (1S7A0749 lid
# x 1242-1413, 1S7A0750 1325-1475 in the source), which showed in the panel window. User 2026-12-08: hide it in the
# panel windows only ("설명판 창만 가리기"). At 150 % with her head at 0.30 the cup's left edge lands at output x 927
# (0749) / 907 (0750), under the panel paper that starts at x 855 (scratchpad ep17/cup/pip_cands.jpg).
LOOK = {   # mode: (scale %, head x in the output, hair top in the output) = 16편's framings
    "F": (140, 0.427, 0.1182), "F2": (170, 0.4135, 0.1021), "FW": (115, 0.4395, 0.2330), "PIP_F": (150, 0.30, 0.125),
    "M": (150, 0.4768, 0.1205), "M2": (175, 0.4772, 0.1045), "MW": (125, 0.4782, 0.1566), "PIP_M": (150, 0.2203, 0.1405),
}
HEAD = [   # (file, from T, to T, (head x, hair top)) in the source frame
    ("S0749", -1e9, 1e9, (0.525, 0.326)),
    ("S0750", -1e9, 1e9, (0.575, 0.289)),
    ("A440", -1e9, 438.0, (0.495, 0.120)),
    ("A440", 438.0, 1e9, (0.408, 0.123)),
    ("A441", -1e9, 1e9, (0.408, 0.123)),
]


# the right edge of 1S7A0749 that a framing may show (source x): 원장A leans into the frame there at times
# (T 507-508, 608-612 and others, scratchpad ep17/edge_0749.raw); 115 % FW showed it under two questions
EDGE_R = {"S0749": 0.935}


def _place(mode, head, key=None):
    sc, ox, oy = LOOK[mode]
    k = sc / 100
    hx, hy = head
    px = ox - (hx - 0.5) * k
    py = oy - (hy - 0.5) * k
    if not mode.startswith("PIP"):   # keep the frame covered: the scaled clip spans p +- k/2
        if key in EDGE_R:             # output x 1 shows source x (1 - px) / k + 0.5
            px = max(px, 1 - (EDGE_R[key] - 0.5) * k)
        px = min(max(px, 1 - k / 2), k / 2)
        py = min(max(py, 1 - k / 2), k / 2)
    return (sc, round(px, 4), round(py, 4))


def _head(key, T):
    for k, a, b, h in HEAD:
        if k == key and a <= T < b:
            return h
    raise KeyError((key, T))


MOTION = {m: _place(m, _head("A440" if "M" in m else "S0749", 600.0 if "M" in m else 0.0)) for m in LOOK}  # fallback
MOTION_PRE = {}


def motion_at(mode, T):
    """Premiere Motion (scale %, x, y) of a camera mode at master time T, placed from the head in the file there."""
    try:
        key, _ = source_for(mode, T)
    except ValueError:
        return MOTION[mode]
    return _place(mode, _head(key, T), key)


# wall above the heads (scratchpad ep17 f_*/m_*.png, 2026-12-08): 1S7A0749 194/195/201 and Canon C440 193-197 match
# as shot; 1S7A0750 (after the break, camera moved in and set darker) 150/150/151 -> lifted to the Canon's 194
GRADE = {"S0750": (150, 194)}


def mic_sources():
    """[(key, offset, duration)] of the main mic files."""
    return [(k, FILES[k][1], FILES[k][2]) for k in MIC]


def mic_for(T):
    """(key, offset) of the main-mic file that has audio at master time T."""
    for k, off, dur in mic_sources():
        if 0 <= T - off <= dur:
            return k, off
    raise ValueError(f"no main-mic audio at T={T:.2f}")


def source_for(mode, T):
    """Return (file_key, source_seconds) for a camera mode at master time T."""
    base = mode[4:] if mode.startswith("PIP_") else mode
    for key in CAMS[base]:
        name, off, dur = FILES[key]
        s = T - off
        if 0 <= s <= dur:
            return key, s
    raise ValueError(f"{mode} has no footage at T={T:.2f}")


def motion_filter(mode, w=1920, h=1080, override=None):
    """ffmpeg filter chain (scale, pad, crop) that places the clip like Premiere Motion."""
    sc, px, py = override if override else MOTION[mode]
    sw = round(w * sc / 100 / 2) * 2
    sh = round(h * sc / 100 / 2) * 2
    ox = round(px * w - sw / 2)
    oy = round(py * h - sh / 2)
    lp, tp = max(0, ox), max(0, oy)
    cx, cy = lp - ox, tp - oy
    pw = max(lp + sw, cx + w)
    ph = max(tp + sh, cy + h)
    pw += pw % 2
    ph += ph % 2
    return f"scale={sw}:{sh},pad={pw}:{ph}:{lp}:{tp}:black,crop={w}:{h}:{cx}:{cy},setsar=1"


def grade_filter(key):
    """ffmpeg filter (with a leading comma) that grades a camera file, or '' if it stays as shot."""
    if key not in GRADE:
        return ""
    a, b = GRADE[key]
    return f",curves=master='0/0 {a / 255:.3f}/{b / 255:.3f} 1/1'"


END_TAIL = (0.05, 0.12)
