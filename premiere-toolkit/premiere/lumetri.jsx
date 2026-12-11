// 기획안9 colour correction (SpeakerAuditV8): Lumetri Color on the one-shot cameras, values by Lumetri property index.
// D.cams maps a source file name to {14: temperature, 16: saturation, 19: exposure, 20: contrast, 21: highlights,
// 22: shadows, 23: whites, 24: blacks}; the full shot (DJI) stays uncorrected as in 기획안9. D.only limits to clip names.
var s = guard(D); app.enableQE(); var qs = qe.project.getActiveSequence();
var effect = null, tried = ["Lumetri 색상 (Lumetri Color)", "Lumetri 색상", "Lumetri Color"];
for (var i = 0; i < tried.length && !effect; i++) { var e = qe.project.getVideoEffectByName(tried[i]); if (e && e.name) effect = e; }
if (!effect) throw Error("Lumetri effect not found");
function lumetri(c) { return comp(c, "AE.ADBE Lumetri"); }
var out = {added: 0, set: 0, names: null};
for (var t = 0; t < 2; t++) {
    var tr = s.videoTracks[t], qt = qs.getVideoTrackAt(t);
    for (var j = 0; j < tr.clips.numItems; j++) {
        var c = tr.clips[j], path = "";
        if (D.only) { var hit = false; for (var o = 0; o < D.only.length; o++) if (D.only[o] === c.name) hit = true; if (!hit) continue; }
        try { path = c.projectItem.getMediaPath(); } catch (e) {}
        var cfg = null;
        for (var key in D.cams) if (nfd(path).indexOf(nfd(key)) >= 0) cfg = D.cams[key];
        if (!cfg) continue;
        var lc = lumetri(c);
        if (!lc) {
            var q = null;
            for (var k = 0; k < qt.numItems; k++) {
                var qi = qt.getItemAt(k);
                if (qi.type === "Clip" && qi.name === c.name && Math.abs(Number(qi.start.ticks) - Number(c.start.ticks)) < 1000) q = qi;
            }
            if (!q) throw Error("no QE clip for " + c.name);
            q.addVideoEffect(effect); out.added++; lc = lumetri(c);
            if (!lc) throw Error("Lumetri missing after add " + c.name);
        }
        if (!out.names) { out.names = []; for (var k = 12; k <= 25; k++) out.names.push(k + ":" + lc.properties[k].displayName); }
        for (var idx in cfg) lc.properties[Number(idx)].setValue(cfg[idx], true);
        out.set++;
    }
}
app.project.save();
return JSON.stringify(out);
