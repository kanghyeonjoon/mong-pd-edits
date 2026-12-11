// move the changes between caption units and between dialogue lines to the speech (D.edits, from caption_sync.py
// --plan). Each edit: B is the new place; x are the clips (track, name, animated) of the unit that ends at xEnd, y those
// of the unit that starts at yStart. The side giving up time is trimmed first and the other side drawn up to B after,
// so no clip is ever laid over another. Setting a clip's start keeps its source in point at the new start, so a slide-in
// plays from B; an animated unit cut in pieces is first joined into its first piece (the one with the slide-in). The
// question's whoosh moves with its start. An edit is skipped if its clips are no longer where the plan saw them.
var s = guard(D), out = {done: 0, skipped: [], bad: []};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function pieces(t, name) {
    var r = [], tr = s.videoTracks[t];
    for (var i = 0; i < tr.clips.numItems; i++) if (tr.clips[i].name === name) r.push(tr.clips[i]);
    r.sort(function (a, b) { return fr(a.start) - fr(b.start); });
    return r;
}
function run(t, name, f, fromStart) {   // the back-to-back pieces of the unit that starts (or ends) at f
    var p = pieces(t, name), r = [], i;
    if (fromStart) {
        for (i = 0; i < p.length && Math.abs(fr(p[i].start) - f) > 1; i++) {}
        if (i === p.length) return r;
        r.push(p[i]);
        for (i++; i < p.length && Math.abs(fr(p[i].start) - fr(r[r.length - 1].end)) <= 1; i++) r.push(p[i]);
    } else {
        for (i = p.length - 1; i >= 0 && Math.abs(fr(p[i].end) - f) > 1; i--) {}
        if (i < 0) return r;
        r.unshift(p[i]);
        for (i--; i >= 0 && Math.abs(fr(r[0].start) - fr(p[i].end)) <= 1; i--) r.unshift(p[i]);
    }
    return r;
}
function join(r) {   // an animated unit's pieces become its first piece, stretched over them
    var end = fr(r[r.length - 1].end);
    for (var i = r.length - 1; i >= 1; i--) r[i].remove(false, false);
    r[0].end = T(end);
    return [r[0]];
}
function sfx(name, f0, d) {
    for (var t = 1; t <= 2; t++) {
        var tr = s.audioTracks[t];
        for (var i = 0; i < tr.clips.numItems; i++) {
            var c = tr.clips[i];
            if (c.name !== name || Math.abs(fr(c.start) - f0) > 1) continue;
            var a = fr(c.start), b = fr(c.end);
            if (d > 0 && a + d < b) { c.start = T(a + d); c.end = T(b + d); } else { c.end = T(b + d); c.start = T(a + d); }   // a start can not pass the end
            return fr(c.start) === a + d && fr(c.end) === b + d;
        }
    }
    return false;
}
for (var k = 0; k < D.edits.length; k++) {
    var e = D.edits[k], B = e.B, X = [], Y = [], i, r, ok = true;
    for (i = 0; i < e.x.length; i++) { r = run(e.x[i][0], e.x[i][1], e.xEnd, false); if (!r.length) ok = false; X.push(r); }
    for (i = 0; i < e.y.length; i++) { r = run(e.y[i][0], e.y[i][1], e.yStart, true); if (!r.length) ok = false; Y.push(r); }
    if (!ok) { out.skipped.push(e.why); continue; }
    if (e.y.length && B > e.yStart) for (i = 0; i < Y.length; i++) if (fr(Y[i][Y[i].length - 1].end) - B < 8) ok = false;   // would vanish
    if (e.x.length && B < e.xEnd) for (i = 0; i < X.length; i++) if (B - fr(X[i][0].start) < 8) ok = false;
    if (!ok) { out.skipped.push(e.why + " (too short)"); continue; }
    for (i = 0; i < Y.length; i++) if (e.y[i][2] && Y[i].length > 1) Y[i] = join(Y[i]);
    if (e.y.length && B > e.yStart) for (i = 0; i < Y.length; i++) {   // y gives up its head
        r = Y[i];
        while (fr(r[0].end) <= B) { r[0].remove(false, false); r.shift(); }
        r[0].start = T(B);
    }
    if (e.x.length && B < e.xEnd) for (i = 0; i < X.length; i++) {   // x gives up its tail
        r = X[i];
        while (fr(r[r.length - 1].start) >= B) { r[r.length - 1].remove(false, false); r.pop(); }
        r[r.length - 1].end = T(B);
    }
    if (e.x.length && B > e.xEnd) for (i = 0; i < X.length; i++) X[i][X[i].length - 1].end = T(B);
    if (e.y.length && B < e.yStart) for (i = 0; i < Y.length; i++) Y[i][0].start = T(B);
    for (i = 0; i < e.sfx.length; i++) if (!sfx(e.sfx[i][0], e.sfx[i][1], B - e.yStart)) out.bad.push(e.why + " whoosh " + e.sfx[i][0]);
    for (i = 0; i < X.length; i++) if (fr(X[i][X[i].length - 1].end) !== B) out.bad.push(e.why + " x " + e.x[i][1] + " ends " + fr(X[i][X[i].length - 1].end));
    for (i = 0; i < Y.length; i++) if (fr(Y[i][0].start) !== B) out.bad.push(e.why + " y " + e.y[i][1] + " starts " + fr(Y[i][0].start));
    out.done++;
}
app.project.save();
return JSON.stringify(out);
