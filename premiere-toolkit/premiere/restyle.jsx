// change colours / stroke / shadow of caption clips already on the timeline (same property order as caption())
var s = guard(D), done = [];
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], c = clipNamed(s.videoTracks[r.tr], r.name); if (!c) throw Error("missing clip " + r.name);
    var p = c.getMGTComponent().properties;
    if (r.base) rgb(p[3], r.base);
    if (r.accc) rgb(p[4], r.accc);
    if (r.sw !== undefined) p[5].setValue(r.sw, false);
    if (r.sc) rgb(p[6], r.sc);
    if (r.so !== undefined) p[10].setValue(r.so, false);
    if (r.sd !== undefined) p[11].setValue(r.sd, false);
    if (r.sb !== undefined) p[12].setValue(r.sb, false);
    done.push(r.name);
}
app.project.save();
return JSON.stringify({done: done.length, first: done[0]});
