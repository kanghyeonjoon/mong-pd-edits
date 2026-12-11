var s = guard(D), done = 0;
for (var i = LO; i < HI; i++) {
    var r = D.rows[i];
    if (r.tpl) { // caption bar: the editable bar template, in time order before anything else on its track (an import
                 // covers the next 5 s of the track; the graphic itself runs 12 hours, so it is cut to its length)
        if (!clipNamed(s.videoTracks[r.tr], r.name)) {
            // while Premiere makes peak files for new media, or after many templates in a row, the import returns a
            // clip at frame 0 and places nothing (2026-10-31): wait and try again a few times (13편, 2026-11-08)
            var g = null;
            for (var tries = 0; tries < 6 && !g; tries++) {
                g = s.importMGT(r.tpl, T(r.f0).ticks, r.tr, 0);
                if (!g || Math.round(Number(g.start.ticks) / FT) !== r.f0) { g = null; $.sleep(4000); }
            }
            if (!g) throw Error("bar " + r.name + " did not land: wait until Premiere is idle and run again");
            $.sleep(400);
            g.end = T(r.f0 + r.n); g.name = r.name;
        }
        done++; continue;
    }
    var it = byPath(r.png); if (!it) throw Error("missing " + r.png);
    var c = place(s.videoTracks[r.tr], it, 0, r.n, r.f0, r.name), dur = r.n / 25;
    if (r.broll) { // 기획안9 HiggsfieldV16: scale 70.4 -> 72.5 %
        var mo = comp(c, "AE.ADBE Motion"), sc = mo.properties[1];
        mo.properties[0].setValue([0.5, 0.5], false);
        rekey(sc); key(sc, c, 0, 70.4); key(sc, c, dur, 72.5);
        // 4-frame fades, but a hard cut where the shot under the photo changes (a fade would show another face)
        if (r.fin || r.fout) {
            var op = comp(c, "AE.ADBE Opacity").properties[0]; rekey(op);
            key(op, c, 0, r.fin ? 0 : 100); key(op, c, 0.16, 100); key(op, c, dur - 0.16, 100); key(op, c, dur, r.fout ? 0 : 100);
        }
    } else if (r.anim) {
        animate(c, r);
    } else if (r.logo) {
        motion(c, 150, 0.5, 0.5);
        var op2 = comp(c, "AE.ADBE Opacity").properties[0]; rekey(op2); key(op2, c, 0, 0); key(op2, c, 0.6, 100);
    }
    done++;
}
var n = {}; for (var t = 0; t < s.videoTracks.numTracks; t++) if (s.videoTracks[t].clips.numItems) n["V" + (t + 1)] = s.videoTracks[t].clips.numItems;
app.project.save();
return JSON.stringify({done: done, tracks: n});
