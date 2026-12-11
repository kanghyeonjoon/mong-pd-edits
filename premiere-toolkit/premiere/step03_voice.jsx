// voice clips: the Adobe Podcast voice (a WAV next to the project, r.path) on A1 and the camera mic (audio-only
// subclip, r.src) on A5; r.keys = [[seconds from the clip start, level]] for the last clip's fade-out.
// D.mute: audio tracks to mute (the camera mic stays in the edit, silent, to bring back where Enhance sounds wrong).
var s = guard(D), done = 0;
if (s.audioTracks.numTracks < D.na) { app.enableQE(); qe.project.getActiveSequence().addTracks(0, 0, D.na - s.audioTracks.numTracks); s = seqByName(D.seq); }
function level(c) { // 볼륨 > 레벨 (dB = 20 log10(v) + 15)
    for (var j = 0; j < c.components.numItems; j++) if (c.components[j].matchName.indexOf("Internal Volume") === 0) return c.components[j].properties[1];
    throw Error("no volume on " + c.name);
}
var before = s.videoTracks[0].clips.numItems + s.videoTracks[1].clips.numItems;
for (var i = LO; i < HI; i++) {
    var r = D.rows[i], it = r.path ? byPath(r.path) : subclip(r.src);
    if (!it) throw Error("missing " + (r.path || r.src));
    var c = place(s.audioTracks[r.tr], it, r["in"], r.n, r.f0, r.name);
    exactIn(c, r["in"], r.n);
    if (r.keys) { var lv = level(c); rekey(lv); for (var k = 0; k < r.keys.length; k++) key(lv, c, r.keys[k][0], r.keys[k][1]); }
    if (r.off) {   // 13편: the PD's off-camera question stays in the timeline but switched off (Shift+E brings it back)
        try { c.disabled = true; } catch (e) { level(c).setValue(0, true); }
    }
    done++;
}
if (HI >= D.rows.length && D.mute) for (var m = 0; m < D.mute.length; m++) s.audioTracks[D.mute[m]].setMute(1);
var after = s.videoTracks[0].clips.numItems + s.videoTracks[1].clips.numItems, n = [];
for (var t = 0; t < s.audioTracks.numTracks; t++) n.push(s.audioTracks[t].clips.numItems);
app.project.save();
return JSON.stringify({done: done, audio: n, video_before: before, video_after: after});
