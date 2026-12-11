// let each background music section (the A4 clips of one name, BGM_n) play on without a jump: a piece that follows the
// piece before it on the timeline starts in the music where that piece ended (cuts on every track leave a jump at each
// cut). Places and lengths stay. The volume keys are in the music's own time (the fade-in at its start), so they keep
// their meaning. The music crossfades put on cuts before (fix_cuts.jsx) are taken off where the music now runs on.
// Like 레퍼런스 채널's bgm_fix.jsx.
var s = guard(D), tr = s.audioTracks[D.track], out = {fixed: {}, xfades: 0, xfade_err: ""};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
var groups = {};
for (var i = 0; i < tr.clips.numItems; i++) { var c = tr.clips[i]; (groups[c.name] = groups[c.name] || []).push(fr(c.start)); }
function at(name, st) { for (var j = 0; j < tr.clips.numItems; j++) { var c = tr.clips[j]; if (c.name === name && fr(c.start) === st) return c; } return null; }
var joins = {};
for (var nm in groups) {
    var starts = groups[nm].sort(function (a, b) { return a - b; }), prevIn = null, prevEnd = null, n = 0;
    for (var p = 0; p < starts.length; p++) {
        var c = at(nm, starts[p]), st = fr(c.start), en = fr(c.end);
        if (p > 0 && st === prevEnd) {
            joins[st] = 1;
            var want = prevIn + (prevEnd - starts[p - 1]);
            if (fr(c.inPoint) !== want) {
                c.inPoint = T(want); c = at(nm, st) || c;
                if (fr(c.start) !== st) { c.start = T(st); c = at(nm, st); }
                if (fr(c.end) !== en) { c.end = T(en); c = at(nm, st); }
                c.outPoint = T(want + en - st); c = at(nm, st);
                if (fr(c.inPoint) !== want || fr(c.start) !== st || fr(c.end) !== en) throw Error(nm + " at " + st + " did not take its new in point");
                n++;
            }
        }
        prevIn = fr(c.inPoint); prevEnd = fr(c.end);
    }
    out.fixed[nm] = [starts.length, n];
}
try {
    app.enableQE();
    var qa = qe.project.getActiveSequence().getAudioTrackAt(D.track);
    for (var i = qa.numTransitions - 1; i >= 0; i--) {
        var t = qa.getTransitionAt(i);
        if (!t || t.name !== D.xfade) continue;
        var mid = Math.round((Number(t.start.secs) + Number(t.end.secs)) / 2 * 25);
        if (joins[mid] || joins[mid - 1] || joins[mid + 1]) { t.remove(); out.xfades++; }
    }
} catch (e) { out.xfade_err = String(e); }
app.project.save();
return JSON.stringify(out);
