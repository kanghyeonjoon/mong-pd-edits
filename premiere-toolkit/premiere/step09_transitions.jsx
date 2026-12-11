// 기획안9 spin / blur / white transitions (EndingMusicV15) on cuts from a one-shot into a full-shot question:
// the outgoing clip's last 6 frames and the incoming clip's first 6 frames scale by (1 + 0.65 u^2), turn +-55 u^2
// degrees and blur 12 u^2 (u goes 0 -> 1 towards the cut); a warm white flash over the 12 frames around the cut
// (opacity 0 6 40 92 40 6 0, every 2 frames).
var s = guard(D); app.enableQE(); var qs = qe.project.getActiveSequence(), out = {clips: 0, flashes: 0};
var blurFx = qe.project.getVideoEffectByName("가우시안 흐림"); if (!blurFx || !blurFx.name) throw Error("blur effect missing");
function ensureBlur(c, t) {
    var b = comp(c, "AE.Impact_Blur_FX"); if (b) return b;
    var qt = qs.getVideoTrackAt(t), q = null;
    for (var k = 0; k < qt.numItems; k++) { var qi = qt.getItemAt(k); if (qi.type === "Clip" && qi.name === c.name && Math.abs(Number(qi.start.ticks) - Number(c.start.ticks)) < 1000) q = qi; }
    if (!q) throw Error("no QE clip " + c.name);
    q.addVideoEffect(blurFx); b = comp(c, "AE.Impact_Blur_FX"); if (!b) throw Error("blur not added " + c.name);
    return b;
}
function spin(r, side, cut) {
    var c = clipNamed(s.videoTracks[r.tr], r.name); if (!c) throw Error("missing " + r.name);
    var b = ensureBlur(c, r.tr), mo = comp(c, "AE.ADBE Motion"), sc = mo.properties[1], rot = mo.properties[4], amt = b.properties[5];
    rekey(sc); rekey(rot); rekey(amt);
    var f0 = Math.round(c.start.ticks / FT), f1 = Math.round(c.end.ticks / FT);
    function at(f, u) { var t = (f - f0) / 25; key(sc, c, t, r.scale * (1 + 0.65 * u * u)); key(rot, c, t, (side === "out" ? 1 : -1) * 55 * u * u); key(amt, c, t, 12 * u * u); }
    if (side === "out") { at(f0, 0); at(cut - 6, 0); for (var f = cut - 5; f < cut; f++) at(f, (f - (cut - 6)) / 6); }
    else { for (var g = cut; g <= cut + 6; g++) at(g, ((cut + 6) - g) / 6); at(f1, 0); }
    out.clips++;
}
var flash = byPath(D.flash);
if (!flash) { app.project.importFiles([D.flash], true, binNamed("그래픽"), false); _paths = null; flash = byPath(D.flash); }
if (!flash) throw Error("flash image missing");
for (var i = 0; i < D.rows.length; i++) {
    var r = D.rows[i];
    spin(r.out, "out", r.cut); spin(r["in"], "in", r.cut);
    var fc = place(s.videoTracks[D.tr_flash], flash, 0, 12, r.cut - 6, "FLASH_" + r.cut);
    var op = comp(fc, "AE.ADBE Opacity").properties[0], vals = [0, 6, 40, 92, 40, 6, 0];
    rekey(op); for (var k = 0; k < vals.length; k++) key(op, fc, 2 * k / 25, vals[k]);
    out.flashes++;
}
app.project.save();
return JSON.stringify(out);
