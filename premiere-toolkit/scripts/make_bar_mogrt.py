"""Make the caption bar as a Premiere graphic template, so each bar on the timeline can be edited in Premiere
(Essential Graphics: the shape's size, colour, stroke and opacity) instead of being a fixed PNG.

Usage: make_bar_mogrt.py
build_premiere.py --copy writes Templates/SHOW_Bar_F.mogrt (green, 원장B) and SHOW_Bar_M.mogrt (brown, 원장A)
next to the project (기획안10's EP10 bars under the 11/12 speakers' names).
The base is Premiere's own "Classic Lower Third One Line" (a Premiere-made template: once placed it is an ordinary
graphic with a text layer and a shape layer). Its shape becomes 기획안9's bar (StyleV2 bar_green_v2 / bar_brown_v2:
1398 x 95 px at 262, 898, corner radius 21, 3 px white rim; in the path, see PATH_OFFSET), its text layer is the
divider "|", and its animation is taken out. Its default length stays 5 s (a one-frame template makes Premiere refuse it), so an import covers the next 5 s of its track: bars are put on
a cleared track in time order, then each is set to its length (the graphic itself runs 12 hours).
Premiere reads the project of the user's language (project_ko_KR.prgraphic, sourceInfoLocalized), so every
language file is written, and it caches a template by capsule id: a changed look needs a new id.

Formats inside project.prgraphic (a zip holding the gzipped project XML), values base64 in StartKeyframeValue:
  Path        int32 2, int32 vertex count, per vertex int32 type (1 = has handles) + 6 float32
              (point x, y, in-handle x, y, out-handle x, y; absolute, y down), then uint8 1 = closed
  Appearance  uint64 byte length + UTF-16LE JSON {"mStyle": {fill / stroke / shadow}, "mVersion": 1};
              colours are 0xRRGGBB integers; mFillColorType 0 = solid, 1 = linear gradient (stops with opacity)
  Source Text uint64 byte length + UTF-16LE JSON {"mTextParam": {...}, "mVersion": 1}
"""
import base64
import copy
import gzip
import io
import json
import os
import re
import struct
import sys
import uuid
import zipfile

BASE = ("/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app/Contents/Essential Graphics/"
        "Lower Thirds/Classic Lower Third One Line.mogrt")
OUT = "/Volumes/Untitled/client/기획안10/편집/Templates"
BAR = {"x": 262, "y": 898, "w": 1398, "h": 95, "r": 21, "rim": 3}   # outer box of the PNG bar, rim inside it
LOOKS = {   # 기획안9 StyleV2 bars: fill colour and alpha (rim white, alpha 245)
    "F": {"fill": (40, 75, 49), "alpha": 211, "name": "SHOW 자막 바 원장B"},
    "M": {"fill": (123, 67, 43), "alpha": 210, "name": "SHOW 자막 바 원장A"},
}
# With the base's animation taken out (below), its shape layer stands still at the base's own transform: a path point
# (x, y) lands at (x - 24, y + 890) on the 1920 x 1080 frame, scale 1 (measured 2026-10-23 with a known rectangle).
PATH_OFFSET = (24, -890)
# The PNG bar's divider between the name and the line (3 x 41 px, white, x 558-560, y 925-965) is the template's text
# layer: "|" in NanumSquareB 45.5, moved from the base's text position by (+360, -3.5) px (measured the same way).
DIVIDER = {"text": "|", "font": "NanumSquareB", "size": 45.5, "move": (360, -3.5)}
KAPPA = 0.5523


def rounded_rect(x0, y0, x1, y1, r):
    """clockwise from the top edge's left end; each corner is one bezier between two vertices"""
    k = r * KAPPA
    v = [  # point, in-handle, out-handle
        ((x0 + r, y0), (x0 + r - k, y0), (x0 + r, y0)), ((x1 - r, y0), (x1 - r, y0), (x1 - r + k, y0)),
        ((x1, y0 + r), (x1, y0 + r - k), (x1, y0 + r)), ((x1, y1 - r), (x1, y1 - r), (x1, y1 - r + k)),
        ((x1 - r, y1), (x1 - r + k, y1), (x1 - r, y1)), ((x0 + r, y1), (x0 + r, y1), (x0 + r - k, y1)),
        ((x0, y1 - r), (x0, y1 - r + k), (x0, y1 - r)), ((x0, y0 + r), (x0, y0 + r), (x0, y0 + r - k)),
    ]
    out = struct.pack("<2i", 2, len(v))
    for p, a, b in v:
        out += struct.pack("<i6f", 1, p[0], p[1], a[0], a[1], b[0], b[1])
    return out + b"\x01"


def wide_json(obj):
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-16le")
    return struct.pack("<Q", len(raw)) + raw


def read_json(raw):
    n = struct.unpack("<Q", raw[:8])[0]
    return json.loads(raw[8:8 + n].decode("utf-16le"))


def param_value(xml, oid):
    m = re.search(r'(<(?:Arb|Point)?VideoComponentParam ObjectID="%d"[^>]*>.*?<StartKeyframeValue[^>]*>)([^<]*)(<)' % oid, xml, re.S)
    return m


def set_arb(xml, oid, blob):
    m = param_value(xml, oid)
    assert m, oid
    return xml[:m.start(2)] + base64.b64encode(blob).decode() + xml[m.end(2):]


def get_arb(xml, oid):
    return base64.b64decode(param_value(xml, oid).group(2))


# 2026-10-31 caption polish (사용자 "자막 퀄리티 조금 더 올려줄 수 있어?"): a denser fill so the coat logo and
# name tag behind the bar stop showing through the line, and a soft shadow that lifts the bar off the white wall
SOLID = {"alpha": 238, "shadow": {"mShadowVisible": True, "mShadowColor": 0x000000, "mShadowOpacity": 35,
                                  "mShadowBlur": 30, "mShadowOffset": 4, "mShadowAngle": 90, "mShadowSize": 0}}


def build(spk, out_name=None, capsule=None, solid=False):
    look = dict(LOOKS[spk], alpha=SOLID["alpha"], name=LOOKS[spk]["name"] + " v2") if solid else LOOKS[spk]
    z = zipfile.ZipFile(BASE)
    d = json.loads(z.read("definition.json"))
    inner_zip = zipfile.ZipFile(io.BytesIO(z.read("project.prgraphic")))
    inner_name = [n for n in inner_zip.namelist() if n.endswith(".prproj")][0]
    xml = gzip.decompress(inner_zip.read(inner_name)).decode("utf-8")
    ids = {name: int(oid) for oid, name in re.findall(
        r'<(?:Arb|Point)?VideoComponentParam ObjectID="(\d+)"[^>]*>.*?<Name>([^<]*)</Name>', xml, re.S)
        if name in ("Source Text", "Path", "Appearance")}
    # the path runs along the rim's inner edge: Premiere strokes a shape outside its path (measured 2026-10-23)
    b, rim, (ox, oy) = BAR, BAR["rim"], PATH_OFFSET
    x0, y0 = b["x"] + rim + ox, b["y"] + rim + oy
    x1, y1 = b["x"] + b["w"] - rim + ox, b["y"] + b["h"] - rim + oy
    xml = set_arb(xml, ids["Path"], rounded_rect(x0, y0, x1, y1, b["r"] - rim))
    app = read_json(get_arb(xml, ids["Appearance"]))
    st = app["mStyle"]
    colour = (look["fill"][0] << 16) | (look["fill"][1] << 8) | look["fill"][2]
    # the fill's alpha: a linear gradient with one colour and one opacity at both stops (a solid fill has no opacity)
    st.update(mFillColor=colour, mFillColorType=1, mFillVisible=True, mStrokeColor=0xFFFFFF, mStrokeVisible=True,
              mStrokeWidth=rim, mShadowVisible=False)
    for stop in st["mGradientInfo"]["mColorStops"]:
        stop["mColor"] = colour
    for stop in st["mGradientInfo"]["mOpacityStops"]:
        stop["mOpacity"] = round(look["alpha"] / 255, 4)
    if solid:
        st.update(SOLID["shadow"])
    xml = set_arb(xml, ids["Appearance"], wide_json(app))
    text = read_json(get_arb(xml, ids["Source Text"]))
    ss = text["mTextParam"]["mStyleSheet"]
    ss["mText"] = DIVIDER["text"]
    ss["mFontName"] = {"mParamValues": [[0, DIVIDER["font"]]]}
    ss["mFontSize"] = {"mParamValues": [[0, DIVIDER["size"]]]}
    ss["mFillColor"] = {"mParamValues": [[0, 0xFFFFFF]]}
    text["mTextParam"]["mShadowVisible"] = False
    xml = set_arb(xml, ids["Source Text"], wide_json(text))
    # the text layer's position (its first point param after Source Text): normalised to the frame
    m = re.search(r'(<PointComponentParam ObjectID="%d"[^>]*>.*?<StartKeyframe>)([^<]*)(<)' % (ids["Source Text"] + 2), xml, re.S)
    vals = m.group(2).split(",")
    vals[1] = repr(float(vals[1]) + DIVIDER["move"][0] / 1920)
    vals[2] = repr(float(vals[2]) + DIVIDER["move"][1] / 1080)
    xml = xml[:m.start(2)] + ",".join(vals) + xml[m.end(2):]
    # the base slides its bar in from the left, fades its text in and fades the whole graphic out at its end
    # (<Keyframes> on the layer and graphic params, kept at the clip's ends by the intro / outro lengths): a still bar
    xml = re.sub(r"<Keyframes>[^<]*</Keyframes>", "", xml)
    xml = re.sub(r"<IntroDuration>\d+</IntroDuration>", "<IntroDuration>0</IntroDuration>", xml)
    xml = re.sub(r"<OutroDuration>\d+</OutroDuration>", "<OutroDuration>0</OutroDuration>", xml)
    xml = xml.replace("Classic Lower Third One Line", look["name"])
    # definition: new id and name, empty text. Premiere reads the project of the user's language
    # (sourceInfoLocalized, project_<locale>.prgraphic, e.g. ko_KR here)
    d["capsuleID"] = capsule or str(uuid.uuid4())   # a new id for each look: Premiere caches a template by its id
    d["capsuleName"] = look["name"]
    for e in d["capsuleNameLocalized"]["strDB"]:
        e["str"] = look["name"]
    for c in d["clientControls"]:
        if c.get("type") == 6:
            for e in c["value"]["strDB"]:
                e["str"] = DIVIDER["text"]
    d["usedFontsLocalized"] = {loc: [DIVIDER["font"]] for loc in d["usedFontsLocalized"]}
    d["sourceInfoLocalized"] = {loc: copy.deepcopy(d["sourceInfoLocalized"]["en_US"]) for loc in d["sourceInfoLocalized"]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as iz:
        iz.writestr(inner_name, gzip.compress(xml.encode("utf-8")))
    out = out_name or os.path.join(OUT, f"EP10_Bar_{spk}.mogrt")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as mz:
        mz.writestr("definition.json", json.dumps(d, ensure_ascii=False, indent=1))
        for name in z.namelist():   # the same project under every language's name
            if name.startswith("project") and name.endswith(".prgraphic"):
                mz.writestr(name, buf.getvalue())
        mz.writestr("thumb.png", z.read("thumb.png"))
    return out


def main():
    for spk in LOOKS:   # a fixed id per version; bump it when the look changes (Premiere caches by id)
        print(build(spk, capsule=str(uuid.uuid5(uuid.NAMESPACE_URL, "ep10-bar-v5-" + spk))))


if __name__ == "__main__":
    main()
