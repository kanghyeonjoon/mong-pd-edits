// sound effects on A2/A3 and the looped music on A4, at the preview mix levels
var s = guard(D), out = {sfx: 0, bgm: 0};
if (s.audioTracks.numTracks < D.na) { app.enableQE(); qe.project.getActiveSequence().addTracks(0, 0, D.na - s.audioTracks.numTracks); s = seqByName(D.seq); }
function level(c) { // 볼륨 > 레벨 (dB = 20 log10(v) + 15)
    for (var j = 0; j < c.components.numItems; j++) if (c.components[j].matchName.indexOf("Internal Volume") === 0) return c.components[j].properties[1];
    throw Error("no volume on " + c.name);
}
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], it = byPath(r.path); if (!it) throw Error("missing " + r.path);
    level(place(s.audioTracks[r.tr], it, 0, r.n, r.f0, r.name)).setValue(r.lv, false);
    out.sfx++;
}
if (HI >= D.rows.length) {
    var b = byPath(D.bgm); if (!b) throw Error("missing " + D.bgm);
    for (var k = 0; k < D.music.length; k++) {
        var m = D.music[k], c = place(s.audioTracks[D.bgm_tr], b, 0, m.n, m.f0, m.name), lv = level(c);
        if (m.keys) { rekey(lv); for (var j = 0; j < m.keys.length; j++) key(lv, c, m.keys[j][0], m.keys[j][1]); }
        else { lv.setTimeVarying(false); lv.setValue(m.lv, false); }
        out.bgm++;
    }
}
app.project.save();
return JSON.stringify(out);
