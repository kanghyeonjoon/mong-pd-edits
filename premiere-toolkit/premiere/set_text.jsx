// change the words of caption clips found by track and name (D.rows: {tr, name, old, new}), every piece of each, in
// the clip's own font, size and weight. A piece whose words are not D.old is left alone and reported. Saves.
var s = guard(D), out = {done: [], bad: []};
for (var i = 0; i < D.rows.length; i++) {
    var r = D.rows[i], tr = s.videoTracks[r.tr], n = 0;
    for (var j = 0; j < tr.clips.numItems; j++) {
        var c = tr.clips[j]; if (c.name !== r.name) continue;
        var p = c.getMGTComponent().properties[0], o = eval("(" + p.getValue() + ")");
        if (o.textEditValue !== r.old) { out.bad.push(r.name + ": " + o.textEditValue); continue; }
        setText(p, r["new"], o.fontEditValue[0], o.fontSizeEditValue[0], o.fontFSBoldValue ? o.fontFSBoldValue[0] : false);
        if (eval("(" + p.getValue() + ")").textEditValue !== r["new"]) out.bad.push(r.name + " did not take"); else n++;
    }
    out.done.push(r.name + " x" + n);
}
app.project.save();
return JSON.stringify(out);
