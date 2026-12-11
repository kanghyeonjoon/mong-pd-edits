// picture changes moved into the pause between two speakers (face_fix.py): D.rolls move the cut between two clips on
// one video track from f to "to" (each clip keeping its sync with the voice: a head keeps the source under the
// timeline, a tail its out point), D.heads move a clip's first frame (sync: true for camera footage, false for a
// panel or its words, whose entrance then plays from the new first frame), D.shifts move a sound to start at "to",
// keeping its length. Every clip is checked first and nothing changes if one is not where the plan saw it. Saves.
var s = guard(D), out = {missing: [], bad: [], rolls: 0, heads: 0, shifts: 0}, i;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function tk(t) { return Number(t.ticks); }
function at(ticks) { var t = new Time(); t.ticks = String(Math.round(ticks)); return t; }
function trk(kind, t) { return kind === "a" ? s.audioTracks[t] : s.videoTracks[t]; }
function find(kind, t, c) { var x = trk(kind, t); for (var j = 0; j < x.clips.numItems; j++) { var y = x.clips[j]; if (y.name === c[0] && fr(y.start) === c[1] && fr(y.end) === c[2]) return y; } return null; }
function head(c, f) {
    var a = fr(c.start), e = fr(c.end), inT = tk(c.inPoint) + (f - a) * FT;
    c.start = T(f); c.inPoint = at(inT); c.outPoint = at(inT + (e - f) * FT);
    if (fr(c.end) !== e) { c.end = T(e); c.outPoint = at(tk(c.inPoint) + (e - f) * FT); }
    return fr(c.start) === f && fr(c.end) === e && Math.abs(tk(c.inPoint) - inT) < FT / 100;
}
function tail(c, f) {
    var a = fr(c.start), inT = tk(c.inPoint);
    c.end = T(f); c.outPoint = at(inT + (f - a) * FT);
    return fr(c.start) === a && fr(c.end) === f && Math.abs(tk(c.inPoint) - inT) < FT / 100;
}
for (i = 0; i < D.rolls.length; i++) { var r = D.rolls[i]; if (!find("v", r.track, r.l)) out.missing.push(r.l.join(" ")); if (!find("v", r.track, r.r)) out.missing.push(r.r.join(" ")); }
for (i = 0; i < D.heads.length; i++) if (!find("v", D.heads[i].track, D.heads[i].clip)) out.missing.push(D.heads[i].clip.join(" "));
for (i = 0; i < D.shifts.length; i++) if (!find("a", D.shifts[i].track, D.shifts[i].clip)) out.missing.push(D.shifts[i].clip.join(" "));
if (out.missing.length) return JSON.stringify(out);
for (i = 0; i < D.rolls.length; i++) {
    var ro = D.rolls[i], L = find("v", ro.track, ro.l), R = find("v", ro.track, ro.r), ok;
    if (ro.to > ro.f) ok = head(R, ro.to) && tail(L, ro.to); else ok = tail(L, ro.to) && head(R, ro.to);   // the side giving up time first
    if (!ok) out.bad.push("roll " + ro.l[0] + "/" + ro.r[0]); else out.rolls++;
}
for (i = 0; i < D.heads.length; i++) {
    var h = D.heads[i], c = find("v", h.track, h.clip);
    if (h.sync) { if (!head(c, h.to)) out.bad.push("head " + h.clip[0]); else out.heads++; }
    else { c.start = T(h.to); if (fr(c.start) !== h.to || fr(c.end) !== h.clip[2]) out.bad.push("start " + h.clip[0]); else out.heads++; }
}
for (i = 0; i < D.shifts.length; i++) {
    var sh = D.shifts[i], w = find("a", sh.track, sh.clip), a0 = fr(w.start), b0 = fr(w.end), d = sh.to - a0;
    if (d > 0 && a0 + d < b0) { w.start = T(a0 + d); w.end = T(b0 + d); } else { w.end = T(b0 + d); w.start = T(a0 + d); }
    if (fr(w.start) !== sh.to || fr(w.end) !== b0 + d) out.bad.push("shift " + sh.clip[0]); else out.shifts++;
}
app.project.save();
return JSON.stringify(out);
