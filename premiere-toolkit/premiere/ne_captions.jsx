// "네" captions from ne_captions.py on D.proj's sequence, whether that project is the active one or only open (guard()
// is ro_state.py's, so Premiere stays on what the user has in front): D.ops[].remove clips go, and for a merge the kept
// "네" clip runs on to the end of the line it takes in and gets its text in the clip's own font and size. Every clip is
// checked first (track, name, first and end frame) and nothing changes if one is not where the plan saw it. Saves that
// project at the end, but Premiere writes only the active project: one that is only open keeps the change in memory
// until it is made active and saved (2026-11-01, 12편 changed while 11편 was active; the file kept its time).
var s = guard(D), p = null, out = {missing: [], bad: [], removed: 0, merged: 0}, i, k;
for (i = 0; i < app.projects.numProjects; i++) if (same(app.projects[i].path, D.proj)) p = app.projects[i];
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function find(c) {   // c: [video track, name, first frame, end frame]
    var x = s.videoTracks[c[0]];
    for (var j = 0; j < x.clips.numItems; j++) { var y = x.clips[j]; if (y.name === c[1] && fr(y.start) === c[2] && fr(y.end) === c[3]) return y; }
    return null;
}
for (i = 0; i < D.ops.length; i++) {
    for (k = 0; k < D.ops[i].remove.length; k++) if (!find(D.ops[i].remove[k])) out.missing.push(D.ops[i].remove[k].join(" "));
    if (D.ops[i].keep && !find(D.ops[i].keep)) out.missing.push(D.ops[i].keep.join(" "));
}
if (out.missing.length) return JSON.stringify(out);
for (i = 0; i < D.ops.length; i++) {
    var op = D.ops[i];
    for (k = 0; k < op.remove.length; k++) { find(op.remove[k]).remove(false, false); out.removed++; }
    if (!op.keep) continue;
    var c = find(op.keep);
    c.end = T(op.end);
    var tp = c.getMGTComponent().properties[0], o = eval("(" + tp.getValue() + ")");
    setText(tp, op.t, o.fontEditValue[0], o.fontSizeEditValue[0], o.fontFSBoldValue ? o.fontFSBoldValue[0] : false);
    var back = eval("(" + tp.getValue() + ")").textEditValue;
    if (fr(c.start) !== op.keep[2] || fr(c.end) !== op.end || back !== op.t) out.bad.push(op.keep[1] + " " + fr(c.start) + "-" + fr(c.end) + " " + back);
    else out.merged++;
}
p.save();
return JSON.stringify(out);
