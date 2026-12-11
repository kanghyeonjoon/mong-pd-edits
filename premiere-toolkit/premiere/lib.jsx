// Shared helpers for the 기획안11/12 Premiere build (run through scripts/run_premiere.py; made from 기획안10's).
// Every step checks that the episode's project and sequence are the active ones before touching anything.
var FT = 10160640000; // ticks per frame at 25 fps
function nfd(s) { // macOS hands paths back as decomposed Hangul; compare everything decomposed
    var o = "";
    for (var i = 0; i < s.length; i++) {
        var c = s.charCodeAt(i);
        if (c >= 0xAC00 && c <= 0xD7A3) {
            var x = c - 0xAC00;
            o += String.fromCharCode(0x1100 + Math.floor(x / 588), 0x1161 + Math.floor((x % 588) / 28));
            if (x % 28) o += String.fromCharCode(0x11A7 + x % 28);
        } else o += s.charAt(i);
    }
    return o;
}
function same(a, b) { return nfd(String(a)) === nfd(String(b)); }
function T(fr) { var t = new Time(); t.ticks = String(Math.round(fr) * FT); return t; }
function loadJSON(p) { var f = new File(p); f.encoding = "UTF-8"; f.open("r"); var s = f.read(); f.close(); return eval("(" + s + ")"); }
function seqByName(n) { for (var i = 0; i < app.project.sequences.numSequences; i++) { var s = app.project.sequences[i]; if (same(s.name, n)) return s; } return null; }
function walk(it, out) { for (var i = 0; i < it.children.numItems; i++) { var c = it.children[i]; if (c.type === 2) walk(c, out); else out.push(c); } return out; }
var _paths = null;
function byPath(p) {
    if (!_paths) { _paths = {}; var a = walk(app.project.rootItem, []); for (var i = 0; i < a.length; i++) { try { _paths[nfd(a[i].getMediaPath())] = a[i]; } catch (e) {} } }
    return _paths[nfd(p)] || null;
}
function binNamed(n) { var r = app.project.rootItem; for (var i = 0; i < r.children.numItems; i++) { var c = r.children[i]; if (c.type === 2 && same(c.name, n)) return c; } return r.createBin(n); }
function clipNamed(tr, n) { for (var i = tr.clips.numItems - 1; i >= 0; i--) if (tr.clips[i].name === n) return tr.clips[i]; return null; }
function clipStarting(tr, fr) { var tk = String(Math.round(fr) * FT); for (var i = 0; i < tr.clips.numItems; i++) if (tr.clips[i].start.ticks === tk) return tr.clips[i]; return null; }
function comp(c, mn) { for (var j = 0; j < c.components.numItems; j++) if (c.components[j].matchName === mn) return c.components[j]; return null; }
function motion(c, scale, x, y) { var m = comp(c, "AE.ADBE Motion"); m.properties[1].setValue(scale, false); m.properties[0].setValue([x, y], true); }
function guard(D) {
    if (!same(app.project.path, D.proj)) throw Error("active project is not " + D.proj + ": " + app.project.path);
    var s = seqByName(D.seq);
    if (!s) throw Error("sequence missing");
    if (!app.project.activeSequence || app.project.activeSequence.sequenceID !== s.sequenceID) app.project.openSequence(s.sequenceID);
    return s;
}
// place a project item (still or A/V) on a track for durFr frames from source second inSec
function place(tr, item, inSec, durFr, startFr, name) {
    var ex = clipNamed(tr, name); if (ex) return ex;
    item.setInPoint(inSec, 4); item.setOutPoint(inSec + durFr / 25, 4);
    tr.overwriteClip(item, T(startFr).ticks);
    var c = clipStarting(tr, startFr); if (!c) throw Error("place failed " + name);
    c.end = T(startFr + durFr); c.name = name; return c;
}
// Premiere rounds a clip's source in point (set on the project item) down to a frame, sometimes one more:
// up to 70 ms early, which shifts the voice against the picture and trims word endings. Set it exactly afterwards.
function exactIn(c, inSec, durFr) {
    var tk = Math.round(inSec * 254016000000), i = new Time(), o = new Time();
    i.ticks = String(tk); o.ticks = String(tk + Math.round(durFr) * FT);
    c.inPoint = i; c.outPoint = o;
}
// caption templates: import on its own track in time order only (an import covers ~2 min of that track)
function setText(p, t, font, size, bold) {
    var o = eval("(" + p.getValue() + ")");
    o.textEditValue = t; o.fontTextRunLength = [t.length]; o.fontEditValue = [font]; o.fontSizeEditValue = [size];
    o.fontFSBoldValue = [!!bold]; o.fontFSItalicValue = [false];
    p.setValue(JSON.stringify(o), false);
}
function rgb(p, c) { p.setColorValue(255, c[0], c[1], c[2], false); }
// r: {tpl, f0, f1, name, t, acc, font, size, bold, base, accc, sw, sc, ha, slant, so, sd, sb, x, y, scale, anim}
function caption(s, vt, r) {
    var tr = s.videoTracks[vt]; var ex = clipNamed(tr, r.name); if (ex) return ex;
    // while Premiere is busy (new media analysed or peak files made, or many templates in a row) the import returns a
    // clip that is on no track and has no MGT component (12-08 17편: "null is not an object"): wait and try again
    var c = null;
    for (var k = 0; k < 6 && !c; k++) {
        c = s.importMGT(r.tpl, T(r.f0).ticks, vt, 0);
        if (!c || Math.round(Number(c.start.ticks) / FT) !== r.f0 || !c.getMGTComponent()) { c = null; $.sleep(4000); }
    }
    if (!c) throw Error("caption " + r.name + " did not land: wait until Premiere is idle and run again");
    $.sleep(400);
    c.end = T(r.f1); c.name = r.name;
    applyCaption(c, r);
    return c;
}
// text, look, position and entrance keys of a caption clip (also used to restyle clips already placed)
function applyCaption(c, r) {
    var p = c.getMGTComponent().properties;
    setText(p[0], r.t, r.font, r.size, r.bold); setText(p[1], r.acc || "", r.font, r.size, r.bold);
    p[2].setValue(r.size, false); rgb(p[3], r.base); rgb(p[4], r.accc || r.base);
    p[5].setValue(r.sw, false); rgb(p[6], r.sc || [0, 0, 0]);
    p[7].setValue(r.ha, false); p[8].setValue(1, false); p[9].setValue(r.slant || 0, false);
    p[10].setValue(r.so || 0, false); p[11].setValue(r.sd || 0, false); p[12].setValue(r.sb || 0, false);
    var mo = comp(c, "AE.ADBE Motion");
    if (!r.anim || !r.anim.pos) mo.properties[0].setTimeVarying(false);
    if (!r.anim || !r.anim.sc) mo.properties[1].setTimeVarying(false);
    motion(c, r.scale || 50, r.x, r.y);
    animate(c, r);
}
// keyframe times are clip media time: a clip's keys start at its in point (stills get one near 3600 s)
function key(p, c, t, v) { var x = new Time(); x.seconds = c.inPoint.seconds + t; p.addKey(x); p.setValueAtKey(x, v, false); }
function rekey(p) { p.setTimeVarying(false); p.setTimeVarying(true); }
// 기획안9 entrance keys: r.anim = {op: [[f, v]], pos: [[f, dx, dy]], sc: [[f, v]]}, f in frames from the clip start,
// position offsets added to (r.x, r.y) (a full-frame still sits at 0.5, 0.5), scale given for Motion scale 50
function animate(c, r) {
    var a = r.anim; if (!a) return;
    var mo = comp(c, "AE.ADBE Motion"), x = r.x === undefined ? 0.5 : r.x, y = r.y === undefined ? 0.5 : r.y, s = r.scale || 50, i;
    if (a.op) { var op = comp(c, "AE.ADBE Opacity").properties[0]; rekey(op); for (i = 0; i < a.op.length; i++) key(op, c, a.op[i][0] / 25, a.op[i][1]); }
    if (a.pos) { var p = mo.properties[0]; rekey(p); for (i = 0; i < a.pos.length; i++) key(p, c, a.pos[i][0] / 25, [x + a.pos[i][1], y + a.pos[i][2]]); }
    if (a.sc) { var sc = mo.properties[1]; rekey(sc); for (i = 0; i < a.sc.length; i++) key(sc, c, a.sc[i][0] / 25, a.sc[i][1] * s / 50); }
}
function subclip(n) { var b = binNamed("원본_분리"); for (var i = 0; i < b.children.numItems; i++) if (same(b.children[i].name, n)) return b.children[i]; throw Error("subclip missing " + n); }
