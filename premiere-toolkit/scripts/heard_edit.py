"""heard.py EPDIR: join the plan's islands from the mic WAV, transcribe the edit, and diff it against the spec's words.
Prints insertions (heard but not planned: leftover tries, crew) and deletions (planned but not heard: clipped words)
with output time and master time."""
import difflib, json, os, re, sys, wave
import numpy as np
from faster_whisper import WhisperModel
ep = sys.argv[1]
sys.path.insert(0, os.path.join(ep, "scripts"))
import cams
plan = json.load(open(os.path.join(ep, "analysis", "edit_plan.json"), encoding="utf-8"))
key = cams.MIC[0]
w = wave.open(os.path.join(ep, "audio", key + "_16k.wav")); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
off = cams.FILES[key][1]
parts, tmap = [], []
for isl in plan["islands"]:
    a, b = int((isl["src0"] - off) * 16000), int((isl["src1"] - off) * 16000)
    tmap.append((isl["t0"], isl["src0"]))
    parts.append(x[a:b])
y = np.concatenate(parts)
m = WhisperModel("deepdml/faster-whisper-large-v3-turbo-ct2", device="cpu", compute_type="int8", local_files_only=True)
segs, _ = m.transcribe(y, language="ko", beam_size=5, word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
heard = [(wd.start, wd.word.strip()) for s in segs for wd in s.words]
def T_of(t):
    best = tmap[0]
    for t0, s0 in tmap:
        if t0 <= t: best = (t0, s0)
    return best[1] + (t - best[0])
norm = lambda s: re.sub(r"[^가-힣0-9a-zA-Z]", "", s)
hc, hown = "", []
for i, (t, wd) in enumerate(heard):
    c = norm(wd); hc += c; hown += [i] * len(c)
pc = norm("".join(ln["say"] for ln in plan["lines"]))
sm = difflib.SequenceMatcher(None, pc, hc, autojunk=False)
for op, a0, a1, b0, b1 in sm.get_opcodes():
    if op == "equal":
        continue
    if b1 > b0:
        t = heard[hown[b0]][0]
    else:
        t = heard[hown[min(b0, len(hown) - 1)]][0]
    pl, hd = pc[a0:a1], hc[b0:b1]
    if len(pl) + len(hd) < 3 and op == "replace":
        continue
    print(f"{op:7s} t={t:7.2f} T={T_of(t):7.2f} | plan: {pl[:40]} | heard: {hd[:40]}")
json.dump(heard, open(os.path.join(ep, "analysis", "heard_edit.json"), "w"), ensure_ascii=False)
