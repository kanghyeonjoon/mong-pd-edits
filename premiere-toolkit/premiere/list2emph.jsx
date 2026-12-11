// A spoken list becomes one emphasis caption per item, each from the moment it is said to the next (사용자 2026-11-15
// 캡처 '실업급여, 상병수당, 긴급복지 생계지원' + "이거 각각 요소들 강조자막으로 만들어줘. 장애연금까지").
// D.lines: the caption pieces (V8) [name, f0, f1, text] that go; D.items: [text, f0, f1]; D.vt: an empty track for the
// new templates (each covers the track for minutes until it is trimmed); bar, name, role (V5-V7) are cut out over
// [D.a, D.b). Every clip is checked before anything changes. Saves.
var s = guard(D), out = {done: []};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function p2(n) { return (n < 10 ? "0" : "") + n; }
function tc(f) { var x = Math.floor(f / 25); return p2(Math.floor(x / 3600)) + ":" + p2(Math.floor(x / 60) % 60) + ":" + p2(x % 60) + ":" + p2(f % 25); }
function razor(ti, f) { app.enableQE(); qe.project.getActiveSequence().getVideoTrackAt(ti).razor(tc(f)); }
function txt(c, k) { return eval("(" + c.getMGTComponent().properties[k].getValue() + ")"); }
var v8 = s.videoTracks[7], lines = [], i, n;
for (i = 0; i < D.lines.length; i++) {
    var L = D.lines[i], got = null;
    for (n = 0; n < v8.clips.numItems; n++) { var c = v8.clips[n]; if (c.name === L[0] && fr(c.start) === L[1] && fr(c.end) === L[2]) got = c; }
    if (!got) throw Error("V8 " + L.join(" ") + " is not there");
    if (txt(got, 0).textEditValue !== L[3]) throw Error(L[0] + " reads " + txt(got, 0).textEditValue);
    lines.push(got);
}
var tv = s.videoTracks[D.vt];
for (n = 0; n < tv.clips.numItems; n++) { var x = tv.clips[n]; if (fr(x.end) > D.a && fr(x.start) < D.b + D.room) throw Error("V" + (D.vt + 1) + " is not free: " + x.name + "@" + fr(x.start)); }
for (var tt = 8; tt <= 17; tt++) {   // nothing on the tracks above the captions may show over the list
    var tr0 = s.videoTracks[tt];
    for (n = 0; n < tr0.clips.numItems; n++) { var y = tr0.clips[n]; if (fr(y.end) > D.a && fr(y.start) < D.b) throw Error("V" + (tt + 1) + " has " + y.name + " over the list"); }
}
for (var ti = 4; ti <= 6; ti++) {
    var tr = s.videoTracks[ti], cutA = false, cutB = false;
    for (n = 0; n < tr.clips.numItems; n++) { var c1 = tr.clips[n]; if (fr(c1.start) < D.a && fr(c1.end) > D.a) cutA = true; if (fr(c1.start) < D.b && fr(c1.end) > D.b) cutB = true; }
    if (cutA) razor(ti, D.a);
    if (cutB) razor(ti, D.b);
    for (n = tr.clips.numItems - 1; n >= 0; n--) { var c2 = tr.clips[n]; if (fr(c2.start) >= D.a && fr(c2.end) <= D.b) { out.done.push("V" + (ti + 1) + " out " + c2.name + " " + fr(c2.start) + "-" + fr(c2.end)); c2.remove(false, false); } }
    for (n = 0; n < tr.clips.numItems; n++) { var c3 = tr.clips[n]; if (fr(c3.end) > D.a && fr(c3.start) < D.b) throw Error("V" + (ti + 1) + " still has " + c3.name); }
}
for (i = 0; i < lines.length; i++) lines[i].remove(false, false);
out.done.push(lines.length + " caption pieces out");
for (i = 0; i < D.items.length; i++) {
    var it = D.items[i], r = {};
    for (var k in D.emph) r[k] = D.emph[k];
    r.t = it[0]; r.acc = it[0]; r.f0 = it[1]; r.f1 = it[2]; r.name = "EMPH_L" + (i + 1) + "_" + it[1];
    var em = caption(s, D.vt, r);
    if (fr(em.start) !== it[1] || fr(em.end) !== it[2]) throw Error(r.name + " is at " + fr(em.start) + "-" + fr(em.end));
    out.done.push("V" + (D.vt + 1) + " " + r.name + " " + it[1] + "-" + it[2] + ": " + txt(em, 0).textEditValue);
}
app.project.save();
return JSON.stringify(out);
