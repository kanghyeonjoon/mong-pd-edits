"""listen.py WAV T0 T1 [T0 T1 ...]: whisper on short windows, no VAD, no prompt (what is really said there)."""
import sys, wave
import numpy as np
from faster_whisper import WhisperModel
wav = sys.argv[1]
w = wave.open(wav); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
m = WhisperModel("deepdml/faster-whisper-large-v3-turbo-ct2", device="cpu", compute_type="int8", local_files_only=True)
a = [float(v) for v in sys.argv[2:]]
for t0, t1 in zip(a[::2], a[1::2]):
    seg = x[int(t0 * sr):int(t1 * sr)]
    if sr != 16000:
        seg = np.interp(np.arange(0, len(seg), sr / 16000), np.arange(len(seg)), seg).astype(np.float32)
    segs, _ = m.transcribe(seg, language="ko", beam_size=5, word_timestamps=True, vad_filter=False, condition_on_previous_text=False)
    print(f"=== {t0:.2f}-{t1:.2f}")
    for s in segs:
        print("  " + " ".join(f"{t0 + wd.start:.2f}:{wd.word.strip()}" for wd in s.words))
