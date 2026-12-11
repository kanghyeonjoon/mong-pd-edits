"""레퍼런스 채널 'tight' pause cuts on the whole source voice, for build_plan.py (13편: the pauses are tightened while the
edit is planned, not afterwards on the timeline as 11·12편's pause_plan.py did).

Same rule and code as pause_plan.tight_cuts (user 2026-10-31: "공백이 너무 긴데 … 레퍼런스 채널은 잘 편집되었는데
클라이언트 병원은 텀이 너무 길어"): a pause of more than 0.30 s between stretches of speech is cut down to about 0.2 s
(0.12 s after the sound ends, 0.08 s before the next first sound), the in-breath too; voiced, loud and recognised-word
frames stay. It runs on the Adobe Podcast voice (work/audio48/<mic>_enhanced.wav), whose quiet room makes the breath
edges clear, with the words of analysis/words.json in source seconds.

Usage: asr-venv python tight_source.py   -> analysis/tight_cuts.json [[T0, T1], ...] in master time
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
W = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cams  # noqa: E402
import pause_plan as pp  # noqa: E402

FPS = 25


def combined_voice(off):
    """work/audio48/MICALL[_enhanced].wav: every main-mic file (cams.MIC) laid at its master offset, the first file's
    start = 0 s, silence between them (48 kHz mono 16-bit). The Adobe voice only when every file has one."""
    import wave
    enh = all(os.path.exists(os.path.join(W, "work", "audio48", k + "_enhanced.wav")) for k in cams.MIC)
    tag = "_enhanced" if enh else ""
    if not enh:
        print("no Adobe Podcast voice for every mic file yet: using the camera mic")
    parts = []
    for k in cams.MIC:
        with wave.open(os.path.join(W, "work", "audio48", k + tag + ".wav"), "rb") as f:
            assert f.getframerate() == 48000 and f.getsampwidth() == 2, k
            x = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").reshape(-1, f.getnchannels())[:, 0]
        parts.append((int(round((cams.FILES[k][1] - off) * 48000)), x))
    out = np.zeros(max(a + len(x) for a, x in parts), dtype="<i2")
    for a, x in parts:
        out[a:a + len(x)] = x
    path = os.path.join(W, "work", "audio48", "MICALL" + tag + ".wav")
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(out.tobytes())
    print("one track of", ", ".join(cams.MIC), "->", path)
    return path


def main():
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    key = cams.MIC[0]
    off = cams.FILES[key][1]
    if len(cams.MIC) > 1:   # 17편: the retake block is on a second mic file: one track with every file at its offset
        voice = combined_voice(off)
    else:
        voice = os.path.join(W, "work", "audio48", key + "_enhanced.wav")
        if not os.path.exists(voice):   # 15·16편: plan on the camera mic until the Adobe Podcast voice is back
            voice = os.path.join(W, "work", "audio48", key + ".wav")
            print("no Adobe Podcast voice yet: using", voice)
    work = os.path.join(W, "work", "tight")
    os.makedirs(work, exist_ok=True)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", voice, "-ac", "1", "-ar", str(pp.SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32)
    (np.clip(x, -1, 1) * 32767).astype("<i2").tofile(os.path.join(work, "audio16k.raw"))
    vad = get_speech_timestamps(x, VadOptions(threshold=0.5, min_speech_duration_ms=30, min_silence_duration_ms=100,
                                              speech_pad_ms=0))
    json.dump([[round(v["start"] / pp.SR, 3), round(v["end"] / pp.SR, 3)] for v in vad], open(os.path.join(work, "vad.json"), "w"))
    words = [{"start": round(w["T0"] - off, 3), "end": round(w["T1"] - off, 3), "word": w["w"].strip()}
             for w in json.load(open(os.path.join(W, "analysis", "words.json"), encoding="utf-8")) if w["T1"] > w["T0"]]
    json.dump([{"start": 0, "end": len(x) / pp.SR, "text": "", "words": words}], open(os.path.join(work, "asr.json"), "w",
              encoding="utf-8"), ensure_ascii=False)
    json.dump({"fps": FPS, "duration": len(x) / pp.SR}, open(os.path.join(work, "meta.json"), "w"))
    ed = pp.ae.Edit(work, {"pause": "tight"})
    cuts = [[round(a + off, 3), round(b + off, 3)] for a, b, why in pp.tight_cuts(ed, words) if why == "쉼"]
    json.dump(cuts, open(os.path.join(W, "analysis", "tight_cuts.json"), "w"))
    print(f"{len(cuts)} pause cuts, {sum(b - a for a, b in cuts):.1f} s over the whole file")


if __name__ == "__main__":
    main()
