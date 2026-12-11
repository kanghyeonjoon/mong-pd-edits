"""Change the words of a question bar in the live timeline (user 2026-10-31: "잠 문제 -> 수면 문제로 바꿔줘").

Usage: thumb-venv python qbar_text.py <id> <old words> <new words> <png> [--apply]
  id    the number in the bar's clip names (QBAR_<id>, Q_<id>, QTXT_<id>)
  png   the bar's PNG in 편집/Assets/gfx (q_NN.png); the new one is written next to it as q_NN_v2.png
The new bar is fitted to the new words like the build did (render_preview.make_qbar); the Q mark and the text move
by the change in the bar's width. Without --apply it writes the PNG and premiere/data/qbar_text.json only.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render_preview as rp  # noqa: E402
import reframe_wide as rw  # noqa: E402


def main():
    qid, old, new, png = sys.argv[1:5]
    gfx = os.path.dirname(rw.rp_cfg()["proj"]) + "/Assets/gfx"
    png_old = os.path.join(gfx, png)
    png_new = os.path.join(gfx, os.path.splitext(png)[0] + "_v2.png")
    tmp = png_new + ".old.png"
    o = rp.make_qbar(old, tmp)
    os.remove(tmp)
    n = rp.make_qbar(new, png_new)
    data = {**rw.rp_cfg(), "id": qid, "old": old, "new": new, "png_old": png_old, "png_new": png_new,
            "dx_txt": round((n[0] - o[0]) / 1920, 5), "dx_q": round((n[2] - o[2]) / 1920, 5)}
    print(json.dumps(data, ensure_ascii=False))
    if "--apply" in sys.argv:
        print(rw.run("qbar_text", data))
    else:
        json.dump(data, open(os.path.join(rw.rp.P, "data", "qbar_text.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
