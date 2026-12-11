"""Re-transcribe the whole live timeline as it plays now (read only): the A1 voice put at its timeline places
(pause_plan.analyse), cut into pieces of at most 20 s at pauses and transcribed one by one with word times
(레퍼런스 채널 retranscribe.py). Writes work/pause/live_words.json (timeline seconds) and its .sig (the A1 layout it was
made from; caption_sync.py uses the words only while the layout is the same).

Usage: asr-venv python listen_live.py
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pause_plan as pp  # noqa: E402

RETRANS = os.path.expanduser("~/.claude/skills/the-component-edit/scripts/mac-premiere/retranscribe.py")
PROMPT = ("클라이언트 병원 원장B, 원장A. 4기 암, 말기 암, 병기, 전이, 생존율, 표적치료제, 면역항암제, "
          "완화의료, 호스피스, 주치의 선생님, 외래 진료, 항암 치료.")


def main():
    live = pp.read_live()
    pp.analyse(live)
    plan = os.path.join(pp.OUT, "retrans_plan.json")
    json.dump({"keep": [[0.0, live["end"] / pp.FPS]], "asr_prompt": PROMPT}, open(plan, "w", encoding="utf-8"),
              ensure_ascii=False)
    out = os.path.join(pp.OUT, "live_words.json")
    subprocess.run([sys.executable, RETRANS, pp.OUT, plan, out], check=True)
    open(out + ".sig", "w").write(hashlib.md5(json.dumps(live["a1"]).encode()).hexdigest())
    print(len(json.load(open(out, encoding="utf-8"))), "words; end", live["end"])


if __name__ == "__main__":
    main()
