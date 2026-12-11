"""Print every clip of the live sequence that touches a frame range (read only).

Usage: timeline_dump.py f0 f1 [f0 f1 ...]
One line per clip: track, name, first frame, end frame, source in/out (s), effects (Motion scale and
whether scale/rotation are keyed, blur amount, Lumetri exposure). Frames are the timeline as it is now.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402

CODE = """
var s = guard(D), out = [];
function fr(t) { return Math.round(Number(t.ticks) / FT); }
function fx(c) {
    var o = [];
    for (var j = 0; j < c.components.numItems; j++) {
        var m = c.components[j], v = "";
        if (m.matchName === "AE.ADBE Motion") v = (m.properties[1].isTimeVarying() ? "S" : "") + (m.properties[4].isTimeVarying() ? "R" : "") + " sc=" + m.properties[1].getValue();
        else if (m.matchName === "AE.Impact_Blur_FX") v = (m.properties[5].isTimeVarying() ? "keys " : "") + "amt=" + m.properties[5].getValue();
        else if (m.matchName === "AE.ADBE Lumetri") v = "exp=" + m.properties[19].getValue();
        else if (m.matchName === "AE.ADBE Opacity" || m.matchName.indexOf("Internal") >= 0 || m.matchName.indexOf("Volume") >= 0) continue;
        o.push(m.matchName.replace("AE.ADBE ", "").replace("AE.", "") + (v ? "(" + v + ")" : ""));
    }
    return o.join(" ");
}
function scan(kind, tracks) {
    for (var t = 0; t < tracks.numTracks; t++)
        for (var i = 0; i < tracks[t].clips.numItems; i++) {
            var c = tracks[t].clips[i], a = fr(c.start), b = fr(c.end);
            for (var k = 0; k < D.ranges.length; k++)
                if (b > D.ranges[k][0] && a < D.ranges[k][1]) {
                    out.push([kind + (t + 1), c.name, a, b, Math.round(c.inPoint.seconds * 1000) / 1000,
                              Math.round(c.outPoint.seconds * 1000) / 1000, fx(c)]);
                    break;
                }
        }
}
scan("V", s.videoTracks); scan("A", s.audioTracks);
return JSON.stringify(out);
"""


def main():
    nums = [int(x) for x in sys.argv[1:]]
    cfg = json.load(open(os.path.join(rp.P, "data", "step02_cameras.json"), encoding="utf-8"))
    d = {"proj": cfg["proj"], "seq": cfg["seq"], "ranges": [nums[i:i + 2] for i in range(0, len(nums), 2)]}
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    for row in rp.call(lib + "\nvar D=" + json.dumps(d, ensure_ascii=False) + ";\n(function(){\n" + CODE + "\n})();"):
        print(*row, sep="  ")


if __name__ == "__main__":
    main()
