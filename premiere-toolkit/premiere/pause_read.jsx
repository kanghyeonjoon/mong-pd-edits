// what pause_plan.py needs from the live timeline: the voice pieces on A1 (with source in points and file), the
// effect sounds (A2, A3), the question flashes (V3) and every caption or bar that slides in (V5, V9 ~ V19), and the end
var s = guard(D), out = {a1: [], sfx: [], flash: [], anim: []};
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function each(tr, fn) { for (var i = 0; i < tr.clips.numItems; i++) fn(tr.clips[i]); }
each(s.audioTracks[0], function (c) { out.a1.push([c.name, fr(c.start), fr(c.end), c.inPoint.seconds]); });
out.voice = s.audioTracks[0].clips.numItems ? s.audioTracks[0].clips[0].projectItem.getMediaPath() : "";
for (var t = 1; t <= 2; t++) each(s.audioTracks[t], function (c) { out.sfx.push([c.name, fr(c.start), fr(c.end)]); });
each(s.videoTracks[2], function (c) { if (c.name.indexOf("FLASH") === 0) out.flash.push([c.name, fr(c.start), fr(c.end)]); });
var AT = [4, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18];
for (var k = 0; k < AT.length; k++) each(s.videoTracks[AT[k]], function (c) {
    if (AT[k] === 4 && c.name.indexOf("QBAR") !== 0) return;   // the speaker bars on V5 do not move
    out.anim.push([AT[k], c.name, fr(c.start), fr(c.end), c.inPoint.seconds]);
});
out.panels = [];
each(s.videoTracks[3], function (c) { out.panels.push([c.name, fr(c.start), fr(c.end), c.inPoint.seconds]); });
out.end = Math.round(Number(s.end) / FT);
return JSON.stringify(out);
