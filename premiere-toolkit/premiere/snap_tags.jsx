// tags and whooshes go with what they belong to (face_sync.py, after caption_retime.jsx moved caption changes): a tag
// (V18) runs exactly with its own emphasis (EMPH_<the tag's number> and the untagged lines right after it), and each whoosh
// in D.owners (clip name -> [video track, owner clip name, length]) starts on its owner's first frame, keeping its
// length; one a cut went through becomes one whole piece again. A
// tag's first piece keeps its source in point when its start moves, so the slide-in plays from the emphasis' first
// frame. A whoosh more than 25 frames off (caption_sync.py moved
// nothing further) is only reported. A tag whose slide-in piece lies before its emphasis becomes that one piece. Saves.
var s = guard(D), out = {tags: [], sfx: [], bad: []}, i, k;
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function pieces(tr, name) {
    var r = []; for (var n = 0; n < tr.clips.numItems; n++) if (tr.clips[n].name === name) r.push(tr.clips[n]);
    r.sort(function (p, q) { return fr(p.start) - fr(q.start); }); return r;
}
var ev = s.videoTracks[16], tg = s.videoTracks[17], names = {}, spans = [];
for (i = 0; i < tg.clips.numItems; i++) names[tg.clips[i].name] = 1;
for (i = 0; i < ev.clips.numItems; i++) spans.push([fr(ev.clips[i].start), fr(ev.clips[i].end), ev.clips[i].name]);
spans.sort(function (p, q) { return p[0] - q[0]; });
function own(nm) {   // the tag's own emphasis (EMPH_<the tag's number>) and the lines that follow it back to back without a
    var id = "EMPH_" + nm.split("_")[1], r = null;   // tag of their own (a two-part emphasis); 12편 9:44 showed one
    for (var n = 0; n < spans.length; n++) {         // emphasis right after another that had no tag
        if (!r && spans[n][2] === id) r = [spans[n][0], spans[n][1]];
        else if (r && spans[n][0] === r[1] && (spans[n][2] === id || !names["TAG_" + spans[n][2].split("_")[1]])) r[1] = spans[n][1];
        else if (r && spans[n][0] > r[1]) break;
    }
    return r;
}
for (var nm in names) {
    var ps = pieces(tg, nm), a = fr(ps[0].start), b = fr(ps[ps.length - 1].end), best = own(nm);
    if (!best) { out.bad.push(nm + " " + a + "-" + b + ": no emphasis of its own"); continue; }
    if (a === best[0] && b === best[1]) continue;
    if (fr(ps[0].end) <= best[0]) { for (k = ps.length - 1; k >= 1; k--) { ps[k].remove(false, false); ps.pop(); } }   // the slide-in piece is
    for (k = ps.length - 1; k >= 1; k--) if (fr(ps[k].start) >= best[1]) { ps[k].remove(false, false); ps.pop(); }   // stretched over the rest
    var first = ps[0], last = ps[ps.length - 1];
    if (fr(last.end) !== best[1]) last.end = T(best[1]);
    if (fr(first.start) !== best[0]) first.start = T(best[0]);
    var na = fr(first.start), nb = fr(last.end);
    if (na !== best[0] || nb !== best[1]) out.bad.push(nm + " now " + na + "-" + nb + ", wanted " + best[0] + "-" + best[1]);
    else out.tags.push(nm + " " + a + "-" + b + " -> " + na + "-" + nb);
}
for (var sn in D.owners) {
    var own = pieces(s.videoTracks[D.owners[sn][0]], D.owners[sn][1]);
    if (!own.length) continue;
    var f0 = fr(own[0].start), hit = null;
    for (var t = 1; t <= 2 && !hit; t++) {
        var p2 = pieces(s.audioTracks[t], sn);
        if (p2.length > 1) {   // a cut went through it: one piece again, the whole sound from the owner's first frame
            for (k = p2.length - 1; k >= 1; k--) p2[k].remove(false, false);
            var w = p2[0], n = D.owners[sn][2], i0 = new Time(), o0 = new Time();
            if (fr(w.start) < f0) { w.end = T(f0 + n); w.start = T(f0); } else { w.start = T(f0); w.end = T(f0 + n); }
            i0.ticks = "0"; o0.ticks = String(n * FT); w.inPoint = i0; w.outPoint = o0;
            if (fr(w.start) !== f0 || fr(w.end) !== f0 + n || Number(w.inPoint.ticks) !== 0) out.bad.push(sn + " rejoined as " + fr(w.start) + "-" + fr(w.end) + " in " + w.inPoint.seconds);
            else out.sfx.push(sn + " rejoined " + f0 + "-" + (f0 + n) + " (" + D.owners[sn][1] + ")");
            p2 = [];
        }
        if (p2.length === 1) hit = p2[0];
    }
    if (!hit) continue;
    var sa = fr(hit.start), sb = fr(hit.end), d = f0 - sa;
    if (!d) continue;
    if (Math.abs(d) > 25) { out.bad.push(sn + " starts " + d + " f from " + D.owners[sn][1]); continue; }
    if (d > 0 && sa + d < sb) { hit.start = T(sa + d); hit.end = T(sb + d); } else { hit.end = T(sb + d); hit.start = T(sa + d); }
    if (fr(hit.start) !== f0 || fr(hit.end) !== sb + d) out.bad.push(sn + " now " + fr(hit.start) + "-" + fr(hit.end));
    else out.sfx.push(sn + " " + sa + " -> " + f0 + " (" + D.owners[sn][1] + ")");
}
app.project.save();
return JSON.stringify(out);
