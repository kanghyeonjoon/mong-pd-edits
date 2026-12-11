// change the words of one question bar (D, from qbar_text.py): the bar PNG is swapped for one fitted to the new words
// (project item D.png_old -> D.png_new; only this question's bar uses it), the question text (V10) gets the new words
// in its own font, and the Q mark (V9) and the text move with the bar's new width (every position key by dx). Each
// piece left by cuts is changed. Nothing changes if a piece's words are not D.old.
var s = guard(D), out = {q: 0, txt: 0, bar: 0};
function pieces(t, name) { var r = [], tr = s.videoTracks[t]; for (var i = 0; i < tr.clips.numItems; i++) if (tr.clips[i].name === name) r.push(tr.clips[i]); return r; }
var bars = pieces(4, "QBAR_" + D.id), qs = pieces(8, "Q_" + D.id), txts = pieces(9, "QTXT_" + D.id);
if (!bars.length || bars.length !== qs.length || qs.length !== txts.length) throw Error("pieces " + bars.length + "/" + qs.length + "/" + txts.length);
for (var i = 0; i < txts.length; i++) {
    var o = eval("(" + txts[i].getMGTComponent().properties[0].getValue() + ")");
    if (!same(o.textEditValue, D.old)) throw Error("piece " + i + " says " + o.textEditValue);
}
var users = 0, tr5 = s.videoTracks[4];
for (var i = 0; i < tr5.clips.numItems; i++) { var c = tr5.clips[i]; try { if (same(c.projectItem.getMediaPath(), D.png_old)) { if (c.name !== "QBAR_" + D.id) throw Error("q PNG also used by " + c.name); users++; } } catch (e) { if (String(e).indexOf("also used") >= 0) throw e; } }
if (users !== bars.length) throw Error("bar PNG used by " + users + " clips, " + bars.length + " bar pieces");
function shift(c, dx) {
    var pr = comp(c, "AE.ADBE Motion").properties[0];
    if (!pr.isTimeVarying()) { var v = pr.getValue(); pr.setValue([v[0] + dx, v[1]], true); return; }
    var k = pr.getKeys();
    for (var j = 0; j < k.length; j++) { var v = pr.getValueAtKey(k[j]); pr.setValueAtKey(k[j], [v[0] + dx, v[1]], true); }
}
var item = byPath(D.png_old);
if (!item || !item.changeMediaPath(D.png_new, true)) throw Error("bar PNG swap failed");
out.bar = bars.length;
for (var i = 0; i < txts.length; i++) {
    var p = txts[i].getMGTComponent().properties, o = eval("(" + p[0].getValue() + ")");
    setText(p[0], D["new"], o.fontEditValue[0], o.fontSizeEditValue[0], o.fontFSBoldValue[0]);
    shift(txts[i], D.dx_txt); out.txt++;
    shift(qs[i], D.dx_q); out.q++;
}
app.project.save();
return JSON.stringify(out);
