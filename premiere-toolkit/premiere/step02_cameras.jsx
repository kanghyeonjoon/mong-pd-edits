var s = guard(D), done = 0, stray = 0;
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], c = place(s.videoTracks[r.tr], subclip(r.src), r["in"], r.n, r.f0, r.name);
    exactIn(c, r["in"], r.n); motion(c, r.sc, r.x, r.y); done++;
}
for (var t = 0; t < s.audioTracks.numTracks; t++) stray += s.audioTracks[t].clips.numItems;
app.project.save();
return JSON.stringify({done: done, v1: s.videoTracks[0].clips.numItems, v2: s.videoTracks[1].clips.numItems, audio_clips: stray});
