// put the full shots (D.rows, from reframe_wide.py) at their new Motion position and scale; the scale keys of a spin-in
// are set key by key. A clip is found on V2 by name and source in point (the timeline may have moved since the read) and
// is left alone if its position or scale is no longer what reframe_wide.py read (changed by hand since). Saves at the end.
var s = guard(D), out = {done: [], skipped: []};
function near(a, b, e) { return Math.abs(a - b) <= e; }
var tr = s.videoTracks[1];
for (var i = 0; i < D.rows.length; i++) {
    var r = D.rows[i], c = null;
    for (var j = 0; j < tr.clips.numItems; j++) { var x = tr.clips[j]; if (x.name === r.name && near(x.inPoint.seconds, r.inS, 0.02)) c = x; }
    if (!c) { out.skipped.push(r.name + " not found"); continue; }
    var m = comp(c, "AE.ADBE Motion"), P = m.properties[0], S = m.properties[1], p = P.getValue();
    if (!near(p[0], r.old.pos[0], 1e-3) || !near(p[1], r.old.pos[1], 1e-3)) { out.skipped.push(r.name + " position changed"); continue; }
    if (S.isTimeVarying()) {
        var k = S.getKeys(), ok = k.length === r.old.skeys.length;
        for (var q = 0; ok && q < k.length; q++) if (!near(S.getValueAtKey(k[q]), r.old.skeys[q][1], 0.01)) ok = false;
        if (!ok) { out.skipped.push(r.name + " scale keys changed"); continue; }
        P.setValue(r.new.pos, true);
        for (var q = 0; q < k.length; q++) S.setValueAtKey(k[q], r.new.skeys[q][1], true);
    } else {
        if (!near(S.getValue(), r.old.scale, 0.01)) { out.skipped.push(r.name + " scale changed"); continue; }
        P.setValue(r.new.pos, true); S.setValue(r.new.scale, true);
    }
    out.done.push(r.name);
}
app.project.save();
return JSON.stringify(out);
