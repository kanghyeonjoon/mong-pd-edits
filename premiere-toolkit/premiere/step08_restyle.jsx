// re-apply text, look, position and entrance keys to caption clips already on the timeline
var s = guard(D), done = 0;
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], c = clipNamed(s.videoTracks[r.vt], r.name); if (!c) throw Error("missing clip " + r.name);
    applyCaption(c, r); done++;
}
app.project.save();
return JSON.stringify({done: done, last: D.rows[HI - 1].name});
