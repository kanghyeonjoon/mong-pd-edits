"""Verbatim re-listen of the current edit's dialogue, to find fillers, stutters and restarts.

Concatenates the plan's islands from the main-mic 16 kHz tracks (output order, so word times are
output seconds) and transcribes without VAD, with a filler prompt so whisper keeps "음/어/그".
Writes asr/edit_verbatim.json.
"""
import json
import os
import sys
import wave

import numpy as np
from faster_whisper import WhisperModel

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cams  # noqa: E402

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 16000
SOURCES = {k: off for k, off, _ in cams.mic_sources()}
MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"
PROMPT = "음, 어, 그, 저, 아, 이제, 그러니까, 네. 말 더듬음과 반복도 그대로 적는다."


def load(path):
    with wave.open(path, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0


def main():
    plan = json.load(open(os.path.join(W, "analysis", "edit_plan.json"), encoding="utf-8"))
    aud = {k: load(os.path.join(W, "audio", k + "_16k.wav")) for k in SOURCES}
    parts = []
    for isl in plan["islands"]:
        key, _ = cams.mic_for(isl["src0"])
        a = int(round((isl["src0"] - SOURCES[key]) * SR))
        n = int(round((isl["src1"] - isl["src0"]) * SR))
        seg = aud[key][max(0, a):max(0, a) + n].copy()
        f = min(64, len(seg) // 2)
        if f:
            seg[:f] *= np.linspace(0, 1, f)
            seg[-f:] *= np.linspace(1, 0, f)
        parts.append(seg)
    x = np.concatenate(parts)
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=True)
    segs, _ = model.transcribe(x, language="ko", beam_size=5, word_timestamps=True, vad_filter=False,
                               condition_on_previous_text=False, initial_prompt=PROMPT)
    out = []
    for s in segs:
        out.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text,
                    "words": [{"s": round(w.start, 3), "e": round(w.end, 3), "w": w.word, "p": round(w.probability, 3)}
                              for w in s.words]})
        print(f"{s.start:7.2f}-{s.end:7.2f} {s.text}", flush=True)
    json.dump(out, open(os.path.join(W, "asr", "edit_verbatim.json"), "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
