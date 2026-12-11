// Swap the sound effects for the clean ones (2026-11-11, "효과음 마다 다 그래서 효과음을 다시 넣던가 해"): each old
// effect's project item is pointed at its new file (changeMediaPath), so every clip that uses it changes and keeps its
// place, length and level; the item takes the new file's name. D.map: [[old path, new path]]. Then every audio clip is
// read back: none may still play an old file (out.clips counts the effect clips). Saves at the end.
var s = guard(D), out = {swapped: [], skipped: [], still_old: [], clips: 0};
for (var i = 0; i < D.map.length; i++) {
    var old = D.map[i][0], neu = D.map[i][1], it = byPath(old);
    if (!it) { if (byPath(neu)) out.skipped.push(old + " already swapped"); else out.skipped.push(old + " not in the project"); continue; }
    if (!it.canChangeMediaPath()) { out.skipped.push(old + " cannot change"); continue; }
    if (!it.changeMediaPath(neu, true)) { out.skipped.push(old + " change failed"); continue; }
    it.name = neu.split("/").pop();
    out.swapped.push(it.name);
}
_paths = null;
var olds = {};
for (var k = 0; k < D.map.length; k++) olds[nfd(D.map[k][0])] = true;
for (var t = 0; t < s.audioTracks.numTracks; t++) {   // every audio track (an episode's later edits may have moved some)
    var tr = s.audioTracks[t];
    for (var j = 0; j < tr.clips.numItems; j++) {
        var c = tr.clips[j], p = "";
        try { p = c.projectItem.getMediaPath(); } catch (e) {}
        if (/SHOW_(SFX|REF)_|SHOW_question/.test(p)) out.clips++;
        if (olds[nfd(p)]) out.still_old.push(c.name);
    }
}
app.project.save();
return JSON.stringify(out);
