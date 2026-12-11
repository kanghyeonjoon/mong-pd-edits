// add the 기획안9 entrance keys to caption and question-bar clips already on the timeline
var s = guard(D), done = 0;
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], c = clipNamed(s.videoTracks[r.tr], r.name); if (!c) throw Error("missing clip " + r.name);
    animate(c, r); done++;
}
app.project.save();
return JSON.stringify({done: done, last: D.rows[HI - 1].name});
