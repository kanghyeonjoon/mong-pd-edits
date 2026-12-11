// the music is one 160 s song started again every 160 s of the first cut (BGM_0, BGM_1, ...: each loop a name). The pauses
// taken out shortened the loops, so some now stop a few seconds before the song's own ending (it dies away from 154.5 s
// of the song) and the next loop starts it again. For each loop in D.groups the level goes from where it is down to
// D.to dB over the last D.frames frames before the next loop, in dB like Premiere's own interpolation, with keys on every
// piece the fade touches (keys are in each piece's media time). Run after bgm_fix.jsx. Saves at the end.
var s = guard(D), tr = s.audioTracks[D.track], out = {};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function level(c) { for (var j = 0; j < c.components.numItems; j++) if (c.components[j].matchName.indexOf("Internal Volume") === 0) return c.components[j].properties[1]; return null; }
function lin(db) { return Math.pow(10, (db - 15) / 20); }   // Premiere's clip Level: dB = 20 log10(v) + 15
function dbOf(v) { return 20 * Math.log(v) / Math.LN10 + 15; }
for (var g = 0; g < D.groups.length; g++) {
    var name = D.groups[g], ps = [];
    for (var i = 0; i < tr.clips.numItems; i++) if (tr.clips[i].name === name) ps.push(tr.clips[i]);
    ps.sort(function (a, b) { return fr(a.start) - fr(b.start); });
    var E = fr(ps[ps.length - 1].end), F0 = E - D.frames, done = [];
    var base = null;
    for (i = 0; i < ps.length; i++) {
        var p = ps[i], a = fr(p.start), b = fr(p.end);
        if (b <= F0) continue;
        var lv = level(p);
        if (lv.isTimeVarying()) throw Error(name + " piece at " + a + " has level keys already");
        if (base === null) base = dbOf(lv.getValue());
        var from = Math.max(a, F0), t0 = p.inPoint.seconds;
        var at = function (f) { return base + (D.to - base) * (f - F0) / D.frames; };
        lv.setTimeVarying(true);
        var keys = [[a, from > a ? base : at(a)], [from, at(from)], [b, at(b)]], want = [];
        for (var k = 0; k < keys.length; k++) {
            var x = new Time(); x.seconds = t0 + (keys[k][0] - a) / 25 - (k === 2 ? 0.001 : 0);
            lv.addKey(x); lv.setValueAtKey(x, lin(keys[k][1]), false); want.push(x.seconds);
        }
        var have = lv.getKeys();   // a key Premiere may have put at the playhead when the level became time-varying goes
        for (k = 0; k < have.length; k++) {
            var keep = false;
            for (var w = 0; w < want.length; w++) if (Math.abs(have[k].seconds - want[w]) < 0.002) keep = true;
            if (!keep) lv.removeKey(have[k]);
        }
        done.push([a, b, Math.round(at(from) * 10) / 10, Math.round(at(b) * 10) / 10]);
    }
    out[name] = done;
}
app.project.save();
return JSON.stringify(out);
