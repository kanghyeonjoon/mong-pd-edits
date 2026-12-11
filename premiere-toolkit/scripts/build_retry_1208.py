"""Run premiere_build.py and, when a step fails because Premiere was busy (a caption bar template that "did not land",
README: bar templates go in while Premiere rests), wait and run again from that step (12-08: the 5th try took).

Usage: asr-venv python build_retry_1208.py [first_step]
"""
import os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
WAIT, TRIES = 100, 8


def main():
    first = sys.argv[1] if len(sys.argv) > 1 else None
    for k in range(TRIES):
        cmd = [sys.executable, "-B", os.path.join(HERE, "premiere_build.py")] + ([first] if first else [])
        print(f"== try {k + 1}: {' '.join(cmd[2:])}", flush=True)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        buf = []
        for line in p.stdout:
            print(line.rstrip(), flush=True)
            buf.append(line)
        p.wait()
        out = "".join(buf)
        m = re.search(r"(step\w+|lumetri|census|check_in) failed", out)
        if p.returncode == 0 and not m:
            print("== build done", flush=True)
            return
        if not m:
            raise SystemExit("== stopped without a step name")
        step = m.group(1)
        if "did not land" not in out and "place failed" not in out:
            raise SystemExit(f"== {step} failed for another reason: not retrying")
        first = step
        print(f"== {step}: Premiere busy, waiting {WAIT} s", flush=True)
        time.sleep(WAIT)
    raise SystemExit("== gave up")


if __name__ == "__main__":
    main()
