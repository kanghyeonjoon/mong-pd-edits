"""Export the whole sequence for upload through Premiere's own exporter (H.264, Match Source - High bitrate, as the
레퍼런스 채널 uploads), then check the file: length, picture size and rate, sound, loudness.

Usage: export_full.py [version, default v3]   (Premiere has the project open; it need not be the active one, nothing
in it changes)
Writes <drive>/client/<episode folder>/내보내기/<project name without 편집>_<version>.mp4. Premiere is busy for the whole
export (about half the video's length).
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402

W = os.path.dirname(HERE)
PRESET = ("/Applications/Adobe Premiere Pro 2026/Adobe Premiere Pro 2026.app/Contents/MediaIO/systempresets/"
          "4E49434B_48323634/00 - Match Source - High bitrate.epr")
CODE = """
var pr = null, s = null;
for (var i = 0; i < app.projects.numProjects; i++) if (same(app.projects[i].path, D.proj)) pr = app.projects[i];
if (!pr) throw Error("project not open: " + D.proj);
for (var j = 0; j < pr.sequences.numSequences; j++) if (same(pr.sequences[j].name, D.seq)) s = pr.sequences[j];
if (!s) throw Error("sequence missing: " + D.seq);
var t0 = new Date().getTime(), st = s.exportAsMediaDirect(D.out, D.preset, 0);
return JSON.stringify({status: String(st), sec: Math.round((new Date().getTime() - t0) / 1000), exists: (new File(D.out)).exists});
"""


def main():
    cfg = json.load(open(os.path.join(W, "premiere", "data", "step06_audio.json"), encoding="utf-8"))
    frames = None
    proj_dir = os.path.dirname(os.path.dirname(cfg["proj"]))   # <episode folder>/편집/x.prproj -> <episode folder>
    name = os.path.splitext(os.path.basename(cfg["proj"]))[0].replace("_편집", "")
    out_dir = os.path.join(proj_dir, "내보내기")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{name}_{sys.argv[1] if len(sys.argv) > 1 else 'v3'}.mp4")
    if os.path.exists(out):
        raise SystemExit(f"{out} is there already")
    d = {"proj": cfg["proj"], "seq": cfg["seq"], "preset": PRESET, "out": out}
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    print(rp.call(lib + "\nvar D=" + json.dumps(d, ensure_ascii=False) + ";\n(function(){\n" + CODE + "\n})();", 3600), flush=True)
    probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels:format=duration,size",
                                       "-of", "json", out], capture_output=True, text=True, check=True).stdout)
    dur = float(probe["format"]["duration"])
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1]
    print(json.dumps({"out": out, "MB": round(int(probe["format"]["size"]) / 2 ** 20), "duration": round(dur, 3),
                      "streams": probe["streams"], "loudness_LUFS": float(lufs)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
