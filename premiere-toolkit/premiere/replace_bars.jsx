// caption bars (V5) as the solid v2 bar template, on the live timeline (data from replace_bars.py; made from 기획안10's).
// V5 must hold exactly D.clips (name, first frame, end frame, in order), else nothing changes. Every clip on V5 is taken
// out; the bars come back in time order, one clip per piece the user cut (an import covers the next 5 s of its
// track, hence the cleared track), then the question bars go back as their PNGs with 기획안9's slide-in on each bar's
// first piece. With D.resume the check and the clearing are skipped and only what is missing is put in.
var s = guard(D), tr = s.videoTracks[4], out = {bars: 0, qbars: 0, missing: []}, i;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function has(name, f0) { for (var k = 0; k < tr.clips.numItems; k++) if (tr.clips[k].name === name && fr(tr.clips[k].start) === f0) return true; return false; }
var items = {};
if (!D.resume) {
    if (tr.clips.numItems !== D.clips.length) return JSON.stringify({count: [tr.clips.numItems, D.clips.length]});
    for (i = 0; i < tr.clips.numItems; i++) {
        var c = tr.clips[i], d = D.clips[i];
        if (c.name !== d.name || fr(c.start) !== d.f0 || fr(c.end) !== d.f1) out.missing.push(d.name + "@" + d.f0);
    }
    if (out.missing.length) return JSON.stringify(out);
    for (i = tr.clips.numItems - 1; i >= 0; i--) tr.clips[i].remove(false, false);
}
// while Premiere is busy (peak files for new media, or just after many template imports) an import of a Premiere-made
// template returns a clip at frame 0 and places nothing (2026-10-31: the 33rd of 87 bars): wait and try again
function importBar(path, f0) {
    for (var k = 0; k < 8; k++) {
        var g = s.importMGT(path, T(f0).ticks, 4, 0);
        if (g && fr(g.start) === f0 && has(g.name, f0)) return g;
        out.retries = (out.retries || 0) + 1;
        $.sleep(4000);
    }
    return null;
}
for (i = 0; i < D.clips.length; i++) {
    var r = D.clips[i];
    if (r.kind !== "bar" || has(r.name, r.f0)) continue;
    var b = importBar(D.tpl[r.spk], r.f0);
    if (!b) throw Error("bar " + r.name + " did not land at " + r.f0 + " after retries: wait until Premiere is idle and resume");
    b.end = T(r.f1); b.name = r.name; out.bars++;
    $.sleep(400);   // a breath between imports: a fast run of them is what made Premiere refuse the template
}
for (i = 0; i < D.clips.length; i++) {
    var q = D.clips[i];
    if (q.kind !== "qbar" || has(q.name, q.f0)) continue;
    var it = byPath(q.png); if (!it) throw Error("missing " + q.png);
    it.setInPoint(0, 4); it.setOutPoint((q.f1 - q.f0) / 25, 4);
    tr.overwriteClip(it, T(q.f0).ticks);
    var c2 = clipStarting(tr, q.f0);
    if (!c2) throw Error("question bar not placed " + q.name);
    c2.end = T(q.f1); c2.name = q.name;
    if (q.anim) animate(c2, q);
    out.qbars++;
}
out.v5 = tr.clips.numItems;
app.project.save();
return JSON.stringify(out);
