"""Transcribe a 16 kHz mono WAV with faster-whisper and keep word timestamps.

Usage: asr.py input.wav output.json
"""
import json
import sys
import time

from faster_whisper import WhisperModel

MODEL = "deepdml/faster-whisper-large-v3-turbo-ct2"
PROMPT = ("클라이언트 병원 한의사 원장B, 원장A. 겨울철 항암 치료, 열이 나기 전에 미리 정해 둘 3가지. "
          "독감 주사, 독감 백신, 미국임상종양학회, 국가암정보센터, 미국 질병통제예방센터, 백혈구, 호중구, 38도, 오한, "
          "체온계, 응급실, 해열제, 주치의, 연락 카드, 냉장고, 봉투, 항암 일정표, 피검사 결과지, 약 목록, 장폐색, 엑스레이, "
          "수액, 미열, 방사선, 면회, 마스크, 손 씻기, 연말 모임, 구독과 좋아요.")


def main():
    src, out = sys.argv[1], sys.argv[2]
    t0 = time.time()
    model = WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=True)
    segments, info = model.transcribe(
        src,
        language="ko",
        beam_size=5,
        word_timestamps=True,
        condition_on_previous_text=False,
        initial_prompt=PROMPT,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 200},
    )
    result = []
    for s in segments:
        result.append({
            "start": round(s.start, 3),
            "end": round(s.end, 3),
            "text": s.text.strip(),
            "avg_logprob": round(s.avg_logprob, 3),
            "no_speech_prob": round(s.no_speech_prob, 3),
            "words": [{"start": round(w.start, 3), "end": round(w.end, 3),
                       "word": w.word, "p": round(w.probability, 3)} for w in (s.words or [])],
        })
        print(f"[{s.start:8.2f}-{s.end:8.2f}] {s.text.strip()}", flush=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"source": src, "duration": info.duration, "model": MODEL,
                   "elapsed_sec": round(time.time() - t0, 1), "segments": result},
                  f, ensure_ascii=False, indent=1)
    print(f"done {out} in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
