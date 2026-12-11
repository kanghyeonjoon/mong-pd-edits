// A caption line (V8) becomes an emphasis caption (사용자 2026-11-15 캡처 + "이거 강조자막으로 해줘"). The line is found by
// name and text (the user cuts pauses meanwhile, so frames move). The emphasis takes the line's place on an empty track
// (D.vt, a new template covers the track for minutes after it), the look of D.emph; the bar, name and role (V5-V7) are
// cut out under it. Saves.
var s = guard(D), out = {done: []};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function p2(n) { return (n < 10 ? "0" : "") + n; }
function tc(f) { var x = Math.floor(f / 25); return p2(Math.floor(x / 3600)) + ":" + p2(Math.floor(x / 60) % 60) + ":" + p2(x % 60) + ":" + p2(f % 25); }
function razor(ti, f) { app.enableQE(); qe.project.getActiveSequence().getVideoTrackAt(ti).razor(tc(f)); }
function txt(c, k) { return eval("(" + c.getMGTComponent().properties[k].getValue() + ")"); }
var dl = clipNamed(s.videoTracks[7], D.name);
if (!dl) throw Error(D.name + " is not on V8");
if (txt(dl, 0).textEditValue !== D.text) throw Error(D.name + " reads " + txt(dl, 0).textEditValue);
var a = fr(dl.start), b = fr(dl.end);
var tv = s.videoTracks[D.vt];
for (var n = 0; n < tv.clips.numItems; n++) { var x = tv.clips[n]; if (fr(x.end) > a && fr(x.start) < a + D.room) throw Error("V" + (D.vt + 1) + " is not free: " + x.name + "@" + fr(x.start)); }
// bar, name, role: split at a and b, the pieces between go
for (var ti = 4; ti <= 6; ti++) {
    var tr = s.videoTracks[ti], cutA = false, cutB = false;
    for (n = 0; n < tr.clips.numItems; n++) { var c = tr.clips[n]; if (fr(c.start) < a && fr(c.end) > a) cutA = true; if (fr(c.start) < b && fr(c.end) > b) cutB = true; }
    if (cutA) razor(ti, a);
    if (cutB) razor(ti, b);
    for (n = tr.clips.numItems - 1; n >= 0; n--) { var c2 = tr.clips[n]; if (fr(c2.start) >= a && fr(c2.end) <= b) { out.done.push("V" + (ti + 1) + " out " + c2.name + " " + fr(c2.start) + "-" + fr(c2.end)); c2.remove(false, false); } }
    for (n = 0; n < tr.clips.numItems; n++) { var c3 = tr.clips[n]; if (fr(c3.end) > a && fr(c3.start) < b) throw Error("V" + (ti + 1) + " still has " + c3.name + " in " + a + "-" + b); }
}
dl.remove(false, false);
var r = D.emph; r.f0 = a; r.f1 = b; r.name = "EMPH_" + a;
var em = caption(s, D.vt, r);
if (fr(em.start) !== a || fr(em.end) !== b) throw Error("emphasis is at " + fr(em.start) + "-" + fr(em.end));
out.done.push("V" + (D.vt + 1) + " " + r.name + " " + a + "-" + b + ": " + txt(em, 0).textEditValue + " / " + txt(em, 1).textEditValue);
app.project.save();
return JSON.stringify(out);
