// set each still / caption clip's end to the planned frame (after a timing change in the data)
var s = guard(D), fixed = [];
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], c = clipNamed(s.videoTracks[r.tr], r.name); if (!c) throw Error("missing clip " + r.name);
    if (Math.round(c.end.ticks / FT) !== r.f1) { fixed.push(r.name + ":" + Math.round(c.end.ticks / FT) + ">" + r.f1); c.end = T(r.f1); }
}
app.project.save();
return JSON.stringify({checked: HI - LO, fixed: fixed});
