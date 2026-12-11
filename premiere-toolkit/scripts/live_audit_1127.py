"""Read-only audit of the live 15편 timeline against the voice under it (2026-11-27 review, 사용자 "효과음을 무음구간에
놓지마", "자막이 안맞아" 8:14 = the next line came up while "음식을" was still being said, "여기 자막없어" 4:28).

Per timeline frame: is the voice heard (Adobe voice file, 10 ms energy over median-22 dB, through the live A1 pieces)?
Reports
  sfx   every effect (A2/A3) that starts where nobody speaks: frames to the next sound and the visual it belongs to
  cap   every change between two dialogue lines / caption units (V8, V17, V10) that falls on speech while a pause is
        within 6 frames (the change belongs in the pause), or more than 3 frames ahead of the next sound in a long pause
  bare  speech with no caption up on V8/V10/V17 and no panel on V4 (and speech under a panel with no caption, listed apart)
  gaps  holes on V1/A1
Usage: python3 live_audit_1127.py [--dump]   (--dump reads Premiere first into work/live_now.json)
"""
import bisect, json, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
LIVE = os.path.join(W, "work", "live_now.json")
DBF = os.path.join(W, "work", "voice_db10_T.npy")   # 17편: indexed by master T
FPS = 25

DUMP = r'''
(function(){
var s = app.project.activeSequence, o = {v: [], a: [], seq: s.name, id: s.sequenceID};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
for (var g = 0; g < 2; g++) { var trs = g ? s.audioTracks : s.videoTracks, dst = g ? o.a : o.v;
  for (var t = 0; t < trs.numTracks; t++) { var l = [];
    for (var i = 0; i < trs[t].clips.numItems; i++) { var c = trs[t].clips[i];
      l.push([c.name, fr(c.start), fr(c.end), Math.round(c.inPoint.seconds*1000)/1000, Math.round(c.outPoint.seconds*1000)/1000]); }
    dst.push(l); } }
o.end = Math.round(Number(s.end) / FT);
var f = new File(OUTP); f.encoding = "UTF-8"; f.open("w"); f.write(JSON.stringify(o)); f.close();
return JSON.stringify({end: o.end, seq: o.seq}); })();
'''


def dump():
    import run_premiere as rp
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    return rp.call(lib + "\nvar OUTP=" + json.dumps(LIVE) + ";\n" + DUMP)


def _voice_rows():
    return json.load(open(os.path.join(W, "premiere", "data", "step03_voice.json"), encoding="utf-8"))["rows"]


def voice_off():
    """clip name -> seconds to add to its in/out points to get master T (17편: two Canon mic files, A440 and A441,
    each with its own offset in cams.FILES; 16편 had one file whose seconds were the master time)."""
    import cams
    off = {}
    for r in _voice_rows():
        src = os.path.basename(r.get("path") or r.get("src") or "")
        key = next((k for k in cams.MIC if k in src), None)
        if key is None:
            raise SystemExit(f"voice row {r['name']}: no mic key in {src}")
        off[r["name"]] = cams.FILES[key][1]
    return off


def to_T(L):
    """Turn the A1 voice and A5 mic clips' in/out points of a live dump into master T, once (in place)."""
    if L.get("_T"):
        return L
    off = voice_off()
    for ti in (0, 4):
        if ti >= len(L["a"]):
            continue
        for c in L["a"][ti]:
            o = off.get(c[0])
            if o is None:
                raise SystemExit(f"A{ti + 1} clip {c[0]} is not in step03_voice.json")
            c[3], c[4] = round(c[3] + o, 3), round(c[4] + o, 3)
    L["_T"] = True
    return L


def voice_db():
    """10 ms energy (dB) of the Adobe voice, indexed by master T * 100 (every voice file at its own offset)."""
    if os.path.exists(DBF):
        return np.load(DBF)
    import cams
    parts = {}
    for r in _voice_rows():
        if r["tr"] == 0:
            key = next(k for k in cams.MIC if k in os.path.basename(r["path"]))
            parts[r["path"]] = cams.FILES[key][1]
    arrs = []
    for path, off in parts.items():
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, check=True).stdout
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        n = len(x) // 160
        arrs.append((int(round(off * 100)), 10 * np.log10((x[:n * 160].reshape(n, 160) ** 2).mean(axis=1) + 1e-10)))
    db = np.full(max(o + len(a) for o, a in arrs) + 1000, -100.0, np.float32)
    for o, a in sorted(arrs):
        db[o:o + len(a)] = a
    np.save(DBF, db.astype(np.float32))
    return db


def tc(f):
    return f"{f // 1500}:{f % 1500 / 25:05.2f}"


def speech_frames(L, db):
    to_T(L)   # 17편: A1 in/out points in master T, the index of voice_db
    loud = db[db > -50]
    thr = float(np.median(loud)) - 22
    n = L["end"]
    sp = np.zeros(n, bool); src = np.full(n, np.nan)
    for name, f0, f1, i0, i1 in L["a"][0]:
        for f in range(max(f0, 0), min(f1, n)):
            t = i0 + (f - f0) / FPS
            k = int(t * 100)
            sp[f] = db[k:k + 4].max() > thr
            src[f] = t
    return sp, src, thr


def runs(mask):
    out, i, n = [], 0, len(mask)
    while i < n:
        if not mask[i]:
            i += 1; continue
        j = i
        while j < n and mask[j]: j += 1
        out.append((i, j)); i = j
    return out


def main():
    if "--dump" in sys.argv:
        print(dump())
    L = json.load(open(LIVE, encoding="utf-8"))
    db = voice_db()
    sp, src, thr = speech_frames(L, db)
    n = L["end"]
    print(f"live end {n} ({tc(n)}), speech threshold {thr:.1f} dB")
    V = L["v"]

    def nxt(f):   # first speech frame >= f
        while f < n and not sp[f]: f += 1
        return f
    def prv(f):   # last speech frame < f
        f -= 1
        while f >= 0 and not sp[f]: f -= 1
        return f
    # ---- sfx
    starts = {}
    for ti in (3, 8, 9, 10, 11, 12, 13, 14, 16, 17):
        if ti < len(V):
            for c in V[ti]: starts.setdefault(c[1], []).append(f"V{ti+1}:{c[0]}")
    print("\n== sfx starting where nobody speaks (next sound >= 3 frames away)")
    sfx_bad = []
    for ti in (1, 2):
        for c in L["a"][ti]:
            s0 = c[1]
            if sp[s0] or (s0 + 1 < n and sp[s0 + 1]): continue
            o = nxt(s0); p = prv(s0)
            if o - s0 >= 3:
                vis = starts.get(s0, [])
                sfx_bad.append((s0, c, o, p, vis))
                print(f"  A{ti+1} {c[0]:<9} {s0}-{c[2]} {tc(s0)}  next sound +{o - s0}  last sound -{s0 - p}  with {vis}")
    print(f"  {len(sfx_bad)} of {len(L['a'][1]) + len(L['a'][2])}")
    # ---- caption changes
    print("\n== caption changes on speech next to a pause / far ahead of the next sound")
    for ti in (7, 16, 9):
        cl = sorted(V[ti], key=lambda c: c[1])
        for a, b in zip(cl, cl[1:]):
            if b[0] == a[0] or b[1] != a[2]: continue
            B = b[1]
            if sp[B - 1] and sp[B]:
                # inside speech: a pause within 6 frames?
                lo = max(B - 6, 0); hi = min(B + 7, n)
                gaps = [(x, y) for x, y in runs(~sp[lo:hi])]
                gaps = [(lo + x, lo + y) for x, y in gaps]
                if gaps:
                    g = min(gaps, key=lambda g: min(abs(g[0] - B), abs(g[1] - B)))
                    print(f"  V{ti+1} {a[0]} -> {b[0]} at {B} {tc(B)}: on speech, pause {g[0]}-{g[1]}")
            elif not sp[B]:
                o = nxt(B); p = prv(B)
                if o - B > 3 and o - p > 8:
                    print(f"  V{ti+1} {a[0]} -> {b[0]} at {B} {tc(B)}: {o - B} frames ahead of the next sound (pause {p+1}-{o})")
    # ---- speech with no caption
    cov = np.zeros(n, bool); pan = np.zeros(n, bool)
    for ti in (7, 9, 16):
        for c in V[ti]: cov[max(c[1], 0):min(c[2], n)] = True
    for c in V[3]: pan[max(c[1], 0):min(c[2], n)] = True
    print("\n== speech with no caption (8+ frames)")
    for x, y in runs(sp & ~cov):
        if y - x >= 8:
            print(f"  {x}-{y} {tc(x)} ({y - x} fr) {'panel up' if pan[x] else 'NO PANEL'}  src {src[x]:.2f}-{src[y-1]:.2f}")
    # ---- gaps
    print("\n== holes on V1 / A1")
    for ti, tr in (("V1", V[0]), ("A1", L["a"][0])):
        prev = 0
        for c in sorted(tr, key=lambda c: c[1]):
            if c[1] > prev: print(f"  {ti} {prev}-{c[1]} {tc(prev)} ({c[1] - prev} fr) before {c[0]}")
            prev = max(prev, c[2])
    json.dump({"sfx": [[s0, c, o, p, vis] for s0, c, o, p, vis in sfx_bad]}, open(os.path.join(W, "work", "live_audit.json"), "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
