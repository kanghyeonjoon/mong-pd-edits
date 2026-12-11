// read back source in/out points of camera and voice clips against the plan (ticks); writes D.out
var s = guard(D), out = [];
for (var i = 0; i < D.rows.length; i++) {
    var r = D.rows[i], tr = r.a ? s.audioTracks[r.tr || 0] : s.videoTracks[r.tr], c = clipNamed(tr, r.name);
    out.push([r.name, c ? Number(c.inPoint.ticks) - Math.round(r["in"] * 254016000000) : null,
              c ? (Number(c.outPoint.ticks) - Number(c.inPoint.ticks)) / FT - r.n : null]);
}
var f = new File(D.out); f.encoding = "UTF-8"; f.open("w"); f.write(JSON.stringify(out)); f.close();
return JSON.stringify({n: out.length});
