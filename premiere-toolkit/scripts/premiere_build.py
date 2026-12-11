"""Build the episode's Premiere project from premiere/data, step by step (premiere/README.md), stopping at the first error.

Usage: premiere_build.py [first_step]     e.g. premiere_build.py step05_captions   (go on from that step)
Run build_premiere.py --copy first. Every step skips the clips that are already there, so a step can run again after an
interruption. At the end the timeline is read back: census_check.py compares every track with the data, check_in
the source in points of the camera and voice clips.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
STEPS = [("step01_setup", 0), ("step01b_subclips", 0), ("step02_cameras", 40), ("step03_voice", 50),
         ("step04_stills", 30), ("step05_captions", 40), ("step06_audio", 30), ("lumetri", 0),
         ("step09_transitions", 0), ("census", 0), ("check_in", 0)]


def run(step, batch):
    t = time.time()
    # 12-08: stream each batch line as it comes (a long step used to print nothing until it ended)
    p = subprocess.Popen([sys.executable, "-B", os.path.join(HERE, "run_premiere.py"), step] + ([str(batch)] if batch else []),
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = []
    for line in p.stdout:
        print(line.rstrip(), flush=True)
        lines.append(line)
    p.wait()
    if p.returncode:
        raise SystemExit(f"{step} failed: {''.join(lines).strip()[-800:]}")
    print(f"-- {step} {time.time() - t:.0f} s", flush=True)


def main():
    names = [s for s, _ in STEPS]
    first = names.index(sys.argv[1]) if len(sys.argv) > 1 else 0
    for step, batch in STEPS[first:]:
        run(step, batch)
    subprocess.run([sys.executable, "-B", os.path.join(HERE, "census_check.py")])
    ci = json.load(open(os.path.join(W, "work", "check_in.json"), encoding="utf-8"))
    off = [x for x in ci if x[1] is None or abs(x[1]) > 0 or abs(x[2]) > 0.01]
    print(f"check_in: {len(ci)} camera and voice clips, {len(off)} off the plan {off[:5]}")


if __name__ == "__main__":
    main()
