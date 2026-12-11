// the full-shot clips (CAM_WIDE_*) on V2 as they are now: place, source in point, file, Motion position and scale, and
// the scale and rotation keys of a spin-in (key times in source seconds)
var s = guard(D), out = [];
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function keys(pr) { var r = []; if (!pr.isTimeVarying()) return r; var k = pr.getKeys(); for (var i = 0; i < k.length; i++) r.push([k[i].seconds, pr.getValueAtKey(k[i])]); return r; }
var tr = s.videoTracks[1];
for (var i = 0; i < tr.clips.numItems; i++) {
    var c = tr.clips[i];
    if (c.name.indexOf("CAM_WIDE_") !== 0) continue;
    var m = comp(c, "AE.ADBE Motion");
    out.push({name: c.name, a: fr(c.start), b: fr(c.end), inS: c.inPoint.seconds, path: c.projectItem.getMediaPath(),
              pos: m.properties[0].getValue(), scale: m.properties[1].getValue(), skeys: keys(m.properties[1]), rkeys: keys(m.properties[4])});
}
return JSON.stringify(out);
