"""Render the whole Premiere sequence through Premiere's own exporter, in chunks, for checking against the preview.

Usage: render_premiere.py [chunk_frames]   (default 2500 frames = 100 s per bridge call)
       render_premiere.py --join          (only join the chunks already rendered)
Writes work/pr_render/chunk_XX.mp4 and joins them into work/pr_render/premiere_full.mp4.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_premiere as rp  # noqa: E402

W = os.path.dirname(HERE)
OUT = os.path.join(W, "work", "pr_render")
PRESET = ("/Applications/Adobe Media Encoder 2026/Adobe Media Encoder 2026.app/Contents/MediaIO/systempresets/"
          "4E49434B_48323634/01 - Match Source - Medium bitrate.epr")


def main():
    if sys.argv[1:] == ["--join"]:
        join(sorted(os.path.join(OUT, f) for f in os.listdir(OUT) if f.startswith("chunk_") and f.endswith(".mp4")))
        return
    chunk = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
    os.makedirs(OUT, exist_ok=True)
    cfg = json.load(open(os.path.join(W, "premiere", "data", "step06_audio.json"), encoding="utf-8"))
    total = sum(m["n"] for m in cfg["music"])
    lib = open(os.path.join(rp.P, "lib.jsx"), encoding="utf-8").read()
    body = open(os.path.join(rp.P, "render_range.jsx"), encoding="utf-8").read()
    data = os.path.join(rp.P, "data", "render_range.json")
    parts = []
    for k, f0 in enumerate(range(0, total, chunk)):
        out = os.path.join(OUT, f"chunk_{k:02d}.mp4")
        json.dump({"proj": cfg["proj"], "seq": cfg["seq"], "preset": PRESET, "f0": f0, "f1": min(total, f0 + chunk),
                   "out": out}, open(data, "w", encoding="utf-8"), ensure_ascii=False)
        res = rp.call(lib + "\n" + f'var D=loadJSON("{data}");var LO=0,HI=0;\n' + "(function(){\n" + body + "\n})();")
        print(f"chunk {k} frames {f0}-{min(total, f0 + chunk)}: {res}", flush=True)
        parts.append(out)
    join(parts)


def join(parts):
    """Video joined as is; audio decoded and joined, since copying AAC adds ~10.7 ms of priming at every join."""
    lst = os.path.join(OUT, "chunks.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{p}'\n" for p in parts)
    video = os.path.join(OUT, "video_only.mp4")
    full = os.path.join(OUT, "premiere_full.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-map", "0:v", "-c", "copy",
                    video], check=True)
    args = sum((["-i", p] for p in parts), [])
    flt = "".join(f"[{i + 1}:a]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, *args, "-filter_complex", flt, "-map", "0:v", "-map", "[a]",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", full], check=True)
    os.remove(video)
    print("joined", full)


if __name__ == "__main__":
    main()
