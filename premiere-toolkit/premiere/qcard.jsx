// The PD's off-camera question as a dark card (13편, user 2026-11-08: "피디 말 나오는 부분 있으면 짜르고 질문으로 대체해줘 …
// 까만색 화면에 불투명도 살짝 낮춰서"): the green question bar goes, a black still at D.rows[i].op % opacity (6-frame fades)
// covers the shot under it, the Q letter turns from the bar's dark green to the accent colour, Q and question text end
// as the card fades out, and the PD's voice clips (A1, and the muted camera mic on A5) are deleted. Saves at the end.
// D.rows: {a, b, fade, op, bartr, qbar, dimtr, dim, qtr, q, ttr, qtxt, qcolor, tend, audio: [[track, name, start, end]]}
var s = guard(D), out = {done: [], skipped: []};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
for (var i = 0; i < D.rows.length; i++) {
    var r = D.rows[i];
    var bar = clipNamed(s.videoTracks[r.bartr], r.qbar);
    if (bar) {
        if (fr(bar.start) !== r.a) { out.skipped.push(r.qbar + " moved"); continue; }
        bar.remove(false, false); out.done.push("removed " + r.qbar);
    }
    var tr = s.videoTracks[r.dimtr];
    if (!clipNamed(tr, r.dim)) {
        for (var j = 0; j < tr.clips.numItems; j++) {
            var x = tr.clips[j];
            if (fr(x.start) < r.b && fr(x.end) > r.a) throw Error("V" + (r.dimtr + 1) + " is busy there: " + x.name);
        }
        var item = byPath(D.black);
        if (!item) {
            var bin = null;
            (function find(it) {
                for (var k = 0; k < it.children.numItems && !bin; k++) {
                    var ch = it.children[k];
                    if (ch.type === 2) find(ch); else { try { if (same(ch.getMediaPath(), D.near)) bin = it; } catch (e) {} }
                }
            })(app.project.rootItem);
            app.project.importFiles([D.black], true, bin || app.project.rootItem, false); _paths = null; item = byPath(D.black);
            if (!item) throw Error("import failed " + D.black);
        }
        var c = place(tr, item, 0, r.b - r.a, r.a, r.dim), n = r.b - r.a;
        var op = comp(c, "AE.ADBE Opacity").properties[0]; rekey(op);
        key(op, c, 0, 0); key(op, c, r.fade / 25, r.op); key(op, c, (n - r.fade) / 25, r.op); key(op, c, n / 25, 0);
        out.done.push(r.dim);
    }
    var q = clipNamed(s.videoTracks[r.qtr], r.q), t = clipNamed(s.videoTracks[r.ttr], r.qtxt);
    if (q) { var p = q.getMGTComponent().properties; rgb(p[3], r.qcolor); rgb(p[4], r.qcolor); q.end = T(r.tend); out.done.push(r.q); }
    else out.skipped.push(r.q + " not found");
    if (t) { t.end = T(r.tend); out.done.push(r.qtxt); } else out.skipped.push(r.qtxt + " not found");
    for (var k2 = 0; k2 < r.audio.length; k2++) {
        var au = r.audio[k2], ac = clipNamed(s.audioTracks[au[0]], au[1]);
        if (!ac) { out.skipped.push(au[1] + " not found"); continue; }
        if (fr(ac.start) !== au[2] || fr(ac.end) !== au[3]) { out.skipped.push(au[1] + " moved"); continue; }
        ac.remove(false, false); out.done.push("removed " + au[1]);
    }
}
app.project.save();
return JSON.stringify(out);
