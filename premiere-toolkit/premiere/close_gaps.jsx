// close the short holes in the picture and the voice (사용자 2026-11-01 on 11편 8:09:17, an empty frame on V1, V2, A1,
// A4 and A5: "여기 짤려있어. 확인해"): a hole of at most D.max frames that V1 and A1 both have between two clips is taken
// out of every track with Premiere's Extract (latest first), so everything after it moves up together and nothing goes
// out of sync. Track targeting and the sequence's In/Out go back to what they were. Saves.
var s = guard(D), out = {holes: [], end: 0}, i;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function holes(tr) {
    var l = [], h = [];
    for (var n = 0; n < tr.clips.numItems; n++) l.push([fr(tr.clips[n].start), fr(tr.clips[n].end)]);
    l.sort(function (p, q) { return p[0] - q[0]; });
    var reach = l.length ? l[0][1] : 0;
    for (n = 1; n < l.length; n++) {
        if (l[n][0] > reach && l[n][0] - reach <= D.max) h.push(reach + "-" + l[n][0]);
        reach = Math.max(reach, l[n][1]);
    }
    return h;
}
var hv = holes(s.videoTracks[0]), ha = holes(s.audioTracks[0]), both = [];
for (i = 0; i < hv.length; i++) for (var j = 0; j < ha.length; j++) if (hv[i] === ha[j]) both.push([Number(hv[i].split("-")[0]), Number(hv[i].split("-")[1])]);
both.sort(function (p, q) { return q[0] - p[0]; });
if (both.length) {
    app.enableQE(); var q = qe.project.getActiveSequence();
    if (!same(q.name, D.seq)) throw Error("QE is not on the sequence: " + q.name);
    var i0 = s.getInPointAsTime(), o0 = s.getOutPointAsTime(), tv = [], ta = [];
    for (i = 0; i < s.videoTracks.numTracks; i++) { tv.push(s.videoTracks[i].isTargeted()); s.videoTracks[i].setTargeted(true, true); }
    for (i = 0; i < s.audioTracks.numTracks; i++) { ta.push(s.audioTracks[i].isTargeted()); s.audioTracks[i].setTargeted(true, true); }
    for (i = 0; i < both.length; i++) {
        var e1 = Math.round(Number(s.end) / FT);
        s.setInPoint(T(both[i][0])); s.setOutPoint(T(both[i][1]));
        q.extract();
        var took = e1 - Math.round(Number(s.end) / FT);
        out.holes.push(both[i][0] + "-" + both[i][1] + (took === both[i][1] - both[i][0] ? "" : " took " + took));
    }
    for (i = 0; i < tv.length; i++) s.videoTracks[i].setTargeted(!!tv[i], true);
    for (i = 0; i < ta.length; i++) s.audioTracks[i].setTargeted(!!ta[i], true);
    if (i0.seconds >= 0 && o0.seconds > 0) { s.setInPoint(i0.seconds); s.setOutPoint(Math.min(o0.seconds, Number(s.end) / 254016000000)); }
}
out.end = Math.round(Number(s.end) / FT);
out.left = {v1: holes(s.videoTracks[0]), a1: holes(s.audioTracks[0])};
app.project.save();
return JSON.stringify(out);
