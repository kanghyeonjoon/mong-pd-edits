// every caption clip's text, accent, font, size, colors and position as Premiere has them now (read only)
var s = guard(D), out = [];
function fr(t) { return Math.round(Number(t.ticks) / FT); }
for (var t = 4; t < s.videoTracks.numTracks; t++) {
    var tr = s.videoTracks[t];
    for (var i = 0; i < tr.clips.numItems; i++) {
        var c = tr.clips[i], m = null; try { m = c.getMGTComponent(); } catch (e) {}
        var row = {tr: t, name: c.name, f0: fr(c.start), f1: fr(c.end)};
        if (m && m.properties.numItems > 12) {
            var p = m.properties, o = eval("(" + p[0].getValue() + ")"), a = eval("(" + p[1].getValue() + ")");
            var mo = comp(c, "AE.ADBE Motion"), pos = mo.properties[0];
            var pv = pos.isTimeVarying() ? pos.getValueAtKey(pos.getKeys()[pos.getKeys().length - 1]) : pos.getValue();
            row.t = o.textEditValue; row.acc = a.textEditValue; row.font = o.fontEditValue[0]; row.size = p[2].getValue();
            row.base = p[3].getColorValue(); row.accc = p[4].getColorValue(); row.sw = p[5].getValue(); row.sc = p[6].getColorValue();
            row.ha = p[7].getValue(); row.slant = p[9].getValue(); row.so = p[10].getValue(); row.sd = p[11].getValue(); row.sb = p[12].getValue();
            row.x = Math.round(pv[0] * 100000) / 100000; row.y = Math.round(pv[1] * 100000) / 100000; row.scale = mo.properties[1].getValue();
            row.bold = o.fontFSBoldValue ? o.fontFSBoldValue[0] : null;
        } else if (m) { row.mgt = m.displayName; row.np = m.properties.numItems; }
        out.push(row);
    }
}
var f = new File(D.out); f.encoding = "UTF-8"; f.open("w"); f.write(JSON.stringify(out)); f.close();
return JSON.stringify({n: out.length});
