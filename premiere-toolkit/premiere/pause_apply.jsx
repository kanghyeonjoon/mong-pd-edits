// take the pauses of D.cuts (pause_plan.py) out of the live timeline on every track (Premiere's Extract), latest first.
// Each cut is put on the timeline again from its A1 voice piece and source seconds (the timeline may have moved since
// the plan) and skipped if it no longer has the planned length. Track targeting goes back to what it was; saves at the end.
var s = guard(D), out = {done: 0, frames: 0, skipped: []}, i;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function seqEnd() { return Math.round(Number(s.end) / FT); }   // Sequence.end is a tick string
app.enableQE(); var q = qe.project.getActiveSequence();
if (!same(q.name, D.seq)) throw Error("QE is not on the live sequence: " + q.name);
var tv = [], ta = [];
for (i = 0; i < s.videoTracks.numTracks; i++) { tv.push(s.videoTracks[i].isTargeted()); s.videoTracks[i].setTargeted(true, true); }
for (i = 0; i < s.audioTracks.numTracks; i++) { ta.push(s.audioTracks[i].isTargeted()); s.audioTracks[i].setTargeted(true, true); }
function place(p, end) {   // timeline frame of source second p[2] in the A1 piece named p[0]
    var tr = s.audioTracks[0];
    for (var j = 0; j < tr.clips.numItems; j++) {
        var c = tr.clips[j];
        if (c.name !== p[0]) continue;
        var a = fr(c.start), b = fr(c.end), f = a + Math.round((p[2] - c.inPoint.seconds) * 25);
        if (end ? (f > a && f <= b) : (f >= a && f < b)) return f;
    }
    return -1;
}
var cuts = D.cuts.slice().sort(function (x, y) { return y.a - x.a; });
for (i = 0; i < cuts.length; i++) {
    var c = cuts[i], a = place(c.pa, false), b = place(c.pb, true);
    if (a < 0 || b < 0 || b - a !== c.n) { out.skipped.push([c.a, c.b, a, b]); continue; }
    var e0 = seqEnd();
    s.setInPoint(T(a)); s.setOutPoint(T(b));   // as Time: seconds round down a frame now and then
    q.extract();   // Premiere clears the In/Out marks after it
    if (e0 - seqEnd() !== c.n) throw Error("extract at " + a + " took " + (e0 - seqEnd()) + " of " + c.n + " frames (after " + out.done + " cuts)");
    out.done++; out.frames += c.n;
}
if (D.target && D.target.v.length) { tv = D.target.v; ta = D.target.a; }   // what the user had, when a run stopped half way
for (i = 0; i < tv.length; i++) s.videoTracks[i].setTargeted(!!tv[i], true);
for (i = 0; i < ta.length; i++) s.audioTracks[i].setTargeted(!!ta[i], true);
out.end = seqEnd();
app.project.save();
return JSON.stringify(out);
