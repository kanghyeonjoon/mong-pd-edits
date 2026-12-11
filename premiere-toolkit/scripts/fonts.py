"""Measure text width from a font file's cmap + hmtx (no external deps)."""
import os
import struct

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "fonts")
FILES = {
    "NanumSquareB": ("NanumSquareB.ttf", None),
    "NanumSquareEB": ("NanumSquareEB.ttf", None),
    "Paperlogy-9Black": ("Paperlogy-9Black.ttf", None),
    "Freesentation-9Black": ("Freesentation-9Black.ttf", None),
    "ChosunCentennial": ("ChosunCentennial_ttf.ttf", None),
    "GyeonggiBatangB": ("GyeonggiBatangB.ttf", None),
    "SBAggroB": ("SBAggroB.ttf", None),
    "NanumBrush": ("NanumScript.ttc", "NanumBrush"),
}
_cache = {}


def _tables(data, base):
    num = struct.unpack(">H", data[base + 4: base + 6])[0]
    tab = {}
    for i in range(num):
        tag, _, off, ln = struct.unpack(">4sIII", data[base + 12 + 16 * i: base + 28 + 16 * i])
        tab[tag] = (off, ln)
    return tab


def _psname(data, tab):
    o, _ = tab[b"name"]
    count, so = struct.unpack(">HH", data[o + 2: o + 6])
    for i in range(count):
        pid, eid, lid, nid, ln, no = struct.unpack(">HHHHHH", data[o + 6 + 12 * i: o + 18 + 12 * i])
        if nid == 6:
            raw = data[o + so + no: o + so + no + ln]
            return raw.decode("utf-16-be", "ignore") if pid in (0, 3) else raw.decode("latin-1")
    return ""


def _load(name):
    if name in _cache:
        return _cache[name]
    fn, face = FILES[name]
    data = open(os.path.join(FONT_DIR, fn), "rb").read()
    bases = [0]
    if data[:4] == b"ttcf":
        n = struct.unpack(">I", data[8:12])[0]
        bases = list(struct.unpack(">%dI" % n, data[12:12 + 4 * n]))
    tab = None
    for b in bases:
        t = _tables(data, b)
        if face is None or _psname(data, t) == face:
            tab = t
            break
    if tab is None:
        raise FileNotFoundError(name)
    upem = struct.unpack(">H", data[tab[b"head"][0] + 18: tab[b"head"][0] + 20])[0]
    nhm = struct.unpack(">H", data[tab[b"hhea"][0] + 34: tab[b"hhea"][0] + 36])[0]
    ho = tab[b"hmtx"][0]
    adv = [struct.unpack(">H", data[ho + 4 * i: ho + 4 * i + 2])[0] for i in range(nhm)]
    co = tab[b"cmap"][0]
    n = struct.unpack(">H", data[co + 2: co + 4])[0]
    cmap = {}
    subs = []
    for i in range(n):
        pid, eid, off = struct.unpack(">HHI", data[co + 4 + 8 * i: co + 12 + 8 * i])
        fmt = struct.unpack(">H", data[co + off: co + off + 2])[0]
        if fmt in (4, 12):
            subs.append((fmt, pid, eid, co + off))
    # a Unicode table: Windows full (3,10) or BMP (3,1), then the Unicode platform; a Mac (1,0) table maps Latin only
    rank = {(3, 10): 0, (3, 1): 1, (0, 4): 2, (0, 3): 3}
    fmt, _, _, o = min(subs, key=lambda x: (rank.get((x[1], x[2]), 9), -x[0]))
    if fmt == 4:
        segx2 = struct.unpack(">H", data[o + 6: o + 8])[0]
        seg = segx2 // 2
        ends = struct.unpack(">%dH" % seg, data[o + 14: o + 14 + segx2])
        starts = struct.unpack(">%dH" % seg, data[o + 16 + segx2: o + 16 + 2 * segx2])
        deltas = struct.unpack(">%dh" % seg, data[o + 16 + 2 * segx2: o + 16 + 3 * segx2])
        ro = o + 16 + 3 * segx2
        ranges = struct.unpack(">%dH" % seg, data[ro: ro + segx2])
        for k in range(seg):
            for c in range(starts[k], ends[k] + 1):
                if c == 0xFFFF:
                    continue
                if ranges[k] == 0:
                    g = (c + deltas[k]) & 0xFFFF
                else:
                    p = ro + 2 * k + ranges[k] + 2 * (c - starts[k])
                    g = struct.unpack(">H", data[p: p + 2])[0]
                    if g:
                        g = (g + deltas[k]) & 0xFFFF
                cmap[c] = g
    else:
        ng = struct.unpack(">I", data[o + 12: o + 16])[0]
        for k in range(ng):
            s, e, g0 = struct.unpack(">III", data[o + 16 + 12 * k: o + 28 + 12 * k])
            for c in range(s, e + 1):
                cmap[c] = g0 + c - s
    o2 = tab[b"OS/2"][0]
    win = sum(struct.unpack(">HH", data[o2 + 74: o2 + 78]))
    _cache[name] = (upem, adv, cmap)
    _em[name] = upem / win if win else 1.0
    return _cache[name]


_em = {}


def ass_em(font):
    """libass sizes a font by winAscent+winDescent, so the em is size * this ratio."""
    _load(font)
    return _em[font]


def width(text, font, px):
    """Advance width in pixels of text at font size px (em size)."""
    upem, adv, cmap = _load(font)
    total = 0
    for ch in text:
        g = cmap.get(ord(ch), 0)
        total += adv[g] if g < len(adv) else adv[-1]
    return total * px / upem


if __name__ == "__main__":
    import sys
    print(width(sys.argv[1], sys.argv[2], float(sys.argv[3])))
