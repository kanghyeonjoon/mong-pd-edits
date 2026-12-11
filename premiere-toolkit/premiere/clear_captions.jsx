// remove clips before a rebuild. D.what (optional): {bars, qbars, tracks: [video track indices to empty], sfx};
// without it: caption bars (V5 BAR_*), every caption on V6-V19 and the sound effects (A2/A3 SFX_*).
// Cameras, voice, panels, photos, logo and music are never touched.
var s = guard(D), n = {bars: 0, qbars: 0, captions: 0, sfx: 0};
var w = D.what || {bars: true, tracks: [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18], sfx: true};
function clear(tr, test, key) { for (var i = tr.clips.numItems - 1; i >= 0; i--) if (test(tr.clips[i].name)) { tr.clips[i].remove(false, false); n[key]++; } }
if (w.bars) clear(s.videoTracks[4], function (nm) { return nm.indexOf("BAR_") === 0; }, "bars");
if (w.qbars) clear(s.videoTracks[4], function (nm) { return nm.indexOf("QBAR_") === 0; }, "qbars");
for (var t = 0; w.tracks && t < w.tracks.length; t++) clear(s.videoTracks[w.tracks[t]], function () { return true; }, "captions");
if (w.sfx) for (var a = 1; a <= 2; a++) clear(s.audioTracks[a], function (nm) { return nm.indexOf("SFX_") === 0; }, "sfx");
app.project.save();
return JSON.stringify(n);
