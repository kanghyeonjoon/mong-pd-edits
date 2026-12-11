// every clip on every track: [name, start frame, end frame]
var s = guard(D), out = {v: [], a: []};
for (var g = 0; g < 2; g++) {
    var trs = g ? s.audioTracks : s.videoTracks, dst = g ? out.a : out.v;
    for (var t = 0; t < trs.numTracks; t++) {
        var tr = trs[t], l = [];
        for (var i = 0; i < tr.clips.numItems; i++) { var c = tr.clips[i]; l.push([c.name, Math.round(c.start.ticks / FT), Math.round(c.end.ticks / FT)]); }
        dst.push(l);
    }
}
var f = new File(D.out); f.encoding = "UTF-8"; f.open("w"); f.write(JSON.stringify(out)); f.close();
return JSON.stringify({v: out.v.length, a: out.a.length});
