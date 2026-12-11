// dialogue captions (V8) from caption_polish.py. V8 must hold exactly D.old (name, first frame, end frame, in order),
// else nothing changes. Its clips are taken out and D.rows come back in time order (a caption template covers the
// next 2 min of its track when it comes in, so each one is cut to its length before the next). With D.resume the
// check and the clearing are skipped and only the rows after the last one already there are put in.
var s = guard(D), tr = s.videoTracks[7], out = {placed: 0, missing: []}, i, start = 0;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
if (!D.resume) {
    if (tr.clips.numItems !== D.old.length) return JSON.stringify({count: [tr.clips.numItems, D.old.length]});
    for (i = 0; i < tr.clips.numItems; i++) {
        var c = tr.clips[i], o = D.old[i];
        if (c.name !== o[0] || fr(c.start) !== o[1] || fr(c.end) !== o[2]) out.missing.push(o[0] + "@" + o[1]);
    }
    if (out.missing.length) return JSON.stringify(out);
    for (i = tr.clips.numItems - 1; i >= 0; i--) tr.clips[i].remove(false, false);
} else {
    var last = tr.clips.numItems ? tr.clips[tr.clips.numItems - 1] : null;
    for (i = 0; i < D.rows.length; i++) if (last && D.rows[i].name === last.name && D.rows[i].f0 === fr(last.start)) start = i + 1;
    if (last && !start) return JSON.stringify({resume: "last clip on V8 is not in the plan: " + last.name});
}
for (i = start; i < D.rows.length; i++) {
    var r = D.rows[i];
    var g = s.importMGT(D.tpl, T(r.f0).ticks, 7, 0);
    if (!g || fr(g.start) !== r.f0) throw Error("caption " + r.name + " did not land at " + r.f0 + " (placed " + i + ")");
    g.end = T(r.f1); g.name = r.name;
    applyCaption(g, r);
    out.placed++;
}
out.v8 = tr.clips.numItems;
app.project.save();
return JSON.stringify(out);
