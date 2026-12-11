// video-only and audio-only subclips of each camera file (an A/V item placed on a track drags its other half onto
// the same-numbered track); safe to run again: it makes only the missing ones and leaves the timeline alone
var s = guard(D);
var bin = binNamed("원본_분리"), out = {made: []};
function hasChild(n) { for (var i = 0; i < bin.children.numItems; i++) if (same(bin.children[i].name, n)) return bin.children[i]; return null; }
for (var k = 0; k < D.media.length; k++) {
    var m = D.media[k], it = byPath(m.path); if (!it) throw Error("missing " + m.path);
    var end = it.getOutPoint().ticks; it.clearInPoint(); it.clearOutPoint();
    var full = it.getOutPoint().ticks;
    if (!hasChild(m.key + "_영상")) { var v = it.createSubClip(m.key + "_영상", "0", full, 0, 1, 0); v.moveBin(bin); out.made.push(m.key + "_영상"); }
    if (m.audio && !hasChild(m.key + "_음성")) { var a = it.createSubClip(m.key + "_음성", "0", full, 0, 0, 1); a.moveBin(bin); out.made.push(m.key + "_음성"); }
}
out.bin = bin.children.numItems;
var left = 0; for (var t = 0; t < s.videoTracks.numTracks; t++) left += s.videoTracks[t].clips.numItems; for (var t = 0; t < s.audioTracks.numTracks; t++) left += s.audioTracks[t].clips.numItems;
out.clips_left = left;
app.project.save();
return JSON.stringify(out);
