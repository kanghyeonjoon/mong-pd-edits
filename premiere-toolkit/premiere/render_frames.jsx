// render single frames D.frames of the live sequence with Premiere's own exporter (not the QE frame grab), keeping the
// sequence's in and out marks as the user left them
var s = guard(D), out = [];
var i0 = s.getInPointAsTime(), o0 = s.getOutPointAsTime();
for (var i = 0; i < D.frames.length; i++) {
    var f = D.frames[i], p = D.dir + "/frame_" + f + ".mp4";
    s.setInPoint(T(f)); s.setOutPoint(T(f + 1));   // as Time: seconds land a frame early now and then
    s.exportAsMediaDirect(p, D.preset, 1);
    out.push(p);
}
if (i0.seconds >= 0 && o0.seconds > 0) { s.setInPoint(i0.seconds); s.setOutPoint(o0.seconds); }
else { s.setInPoint(0); s.setOutPoint(Number(s.end) / 254016000000); }   // no marks before (an Extract clears them): the whole sequence
return JSON.stringify({frames: out, marks: [i0.seconds, o0.seconds]});
