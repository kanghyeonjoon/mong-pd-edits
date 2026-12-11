"""Mouth strips from both one-shot cameras over a stretch of master time, to see who is talking.

Usage: lips.py T0 T1 [out.jpg]   (top row 원장B's camera, bottom row 원장A's, 4 frames a second)
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# face boxes in source coordinates (x0, y0, w, h as fractions), from the head-top measurements
FACE = {"F": (0.39, 0.17, 0.22, 0.22), "M": (0.40, 0.19, 0.22, 0.22)}


def main():
    T0, T1 = float(sys.argv[1]), float(sys.argv[2])
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(W, "work", "lips", f"lips_{T0:.1f}.jpg")
    n = max(1, int(round((T1 - T0) * 4)))
    rows = []
    for spk in ("F", "M"):
        key, s = cams.source_for(spk, T0)
        x, y, w, h = FACE[spk]
        png = out + f".{spk}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s:.3f}", "-i", os.path.join(cams.SRC, cams.FILES[key][0]),
                        "-t", f"{T1 - T0:.3f}", "-vf", f"fps=4,crop=iw*{w}:ih*{h}:iw*{x}:ih*{y},scale=160:-2,tile={n}x1",
                        "-frames:v", "1", png], check=True)
        rows.append(png)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", rows[0], "-i", rows[1], "-filter_complex", "vstack=2", out], check=True)
    for r in rows:
        os.remove(r)
    print(out)


if __name__ == "__main__":
    main()
