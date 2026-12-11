"""Export the whole sequence through Adobe Media Encoder (the same preset as export_full.py, H.264 Match Source - High
bitrate), so Premiere stays free for whoever works in it meanwhile (2026-12-04: 레퍼런스 채널 기획안17 was the active
project when the user asked for 16편's private upload). The episode's project only has to be open, not active; nothing
in it changes.

Usage: export_ame.py vN          queue the job in Media Encoder and start it
       export_ame.py vN --wait   then wait for the file and check it (length, picture, sound, loudness)
Writes <drive>/client/<episode folder>/내보내기/<project name without 편집>_vN.mp4.
"""
import json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_premiere as rp
from export_full import PRESET

W = os.path.dirname(HERE)
CODE = """
var pr = null, s = null;
for (var i = 0; i < app.projects.numProjects; i++) if (same(app.projects[i].path, D.proj)) pr = app.projects[i];
if (!pr) throw Error("project not open: " + D.proj);
for (var j = 0; j < pr.sequences.numSequences; j++) if (same(pr.sequences[j].name, D.seq)) s = pr.sequences[j];
if (!s) throw Error("sequence missing: " + D.seq);
app.encoder.launchEncoder();
var id = app.encoder.encodeSequence(s, D.out, D.preset, app.encoder.ENCODE_ENTIRE, 1);
app.encoder.startBatch();
return JSON.stringify({job: String(id), end: Math.round(Number(s.end) / FT), active: app.project.path});
"""


def out_path(ver):
    cfg = json.load(open(os.path.join(W, "premiere", "data", "step06_audio.json"), encoding="utf-8"))
    proj_dir = os.path.dirname(os.path.dirname(cfg["proj"]))
    name = os.path.splitext(os.path.basename(cfg["proj"]))[0].replace("_편집", "")
    os.makedirs(os.path.join(proj_dir, "내보내기"), exist_ok=True)
    return cfg, os.path.join(proj_dir, "내보내기", f"{name}_{ver}.mp4")


def probe(out):
    try:
        p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                       "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels:format=duration,size",
                                       "-of", "json", out], capture_output=True, text=True, check=True).stdout)
        return p if "format" in p and float(p["format"].get("duration", 0)) > 0 else None
    except Exception:
        return None


def main():
    ver = sys.argv[1]
    cfg, out = out_path(ver)
    if "--wait" not in sys.argv:
        if os.path.exists(out):
            raise SystemExit(f"{out} is there already")
        lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
        d = {"proj": cfg["proj"], "seq": cfg["seq"], "preset": PRESET, "out": out}
        print(rp.call(lib + "\nvar D=" + json.dumps(d, ensure_ascii=False) + ";\n(function(){\n" + CODE + "\n})();", 300), flush=True)
        return
    want = float(sys.argv[sys.argv.index("--wait") + 1]) if len(sys.argv) > sys.argv.index("--wait") + 1 else 0
    t0, last = time.time(), -1
    while time.time() - t0 < 3600:
        p = probe(out) if os.path.exists(out) else None
        size = os.path.getsize(out) if os.path.exists(out) else 0
        if p and (not want or abs(float(p["format"]["duration"]) - want) < 0.5) and size == last:
            break
        last = size
        time.sleep(20)
    else:
        raise SystemExit("no finished file after an hour")
    dur = float(p["format"]["duration"])
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", out, "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1]
    print(json.dumps({"out": out, "MB": round(int(p["format"]["size"]) / 2 ** 20), "duration": round(dur, 3),
                      "streams": p["streams"], "loudness_LUFS": float(lufs), "sec": round(time.time() - t0)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
