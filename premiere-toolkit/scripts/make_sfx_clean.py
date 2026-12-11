"""Clean sound effects for 클라이언트 (user 2026-11-11: "효과음 마다 다 그래서 효과음을 다시 넣던가 해" — every effect crackled).

The effects since 기획안9 (SFX_ReferenceV10, SHOW_REF_*) were cut from a reference video: 44.1 kHz, cut off at
16 kHz (a lossy track) and, for list / warning / brush, mostly broadband noise, which plays as static. These are
synthesised instead, at 48 kHz (the sequence rate, so Premiere conforms nothing): tones for the frequent ones (the list
pop runs 41 times an episode), low-passed swept noise only for the whoosh and the brush strokes, every tail faded to
silence. Each file keeps the length of the one it replaces (Premiere's changeMediaPath keeps the clips) and its loudness
(95th percentile of 10 ms RMS), so the clip levels in the edit stay right.

Usage: python make_sfx_clean.py   -> ~/클로드코드/client/SFX_clean/SHOW_SFX_*.wav and _미리듣기.wav (old, new per kind)
"""
import os
import subprocess
import wave

import numpy as np

SR = 48000
OUT = os.path.expanduser("~/클로드코드/client/SFX_clean")
OLD = os.path.expanduser("~/클로드코드/client/scripts-repo/editing-history/ep9-20261015/project/Assets")
rng = np.random.default_rng(11)

# new name: (old file, its length s, loudness to match dBFS, what it is)
KINDS = {
    "SHOW_SFX_pop.wav": ("SFX_ReferenceV10/SHOW_REF_list.wav", "숫자·노랑 강조, 설명판 항목: 짧은 '뽁'"),
    "SHOW_SFX_sparkle.wav": ("SFX_ReferenceV10/SHOW_REF_pastel.wav", "제목·파스텔 강조: 반짝이는 종소리"),
    "SHOW_SFX_whoosh.wav": ("SFX_ReferenceV10/SHOW_REF_transition.wav", "설명판·전환: 부드러운 바람 소리"),
    "SHOW_SFX_alert.wav": ("SFX_ReferenceV10/SHOW_REF_warning.wav", "빨간 경고 강조: '띠-딩' 두 음"),
    "SHOW_SFX_brush.wav": ("SFX_ReferenceV10/SHOW_REF_brush.wav", "붓글씨 인용 강조: 낮은 '슥'"),
    "SHOW_SFX_brush2.wav": ("SFX_ReferenceV10/SHOW_REF_brush2.wav", "손글씨 강조: 짧은 '슥'"),
    "SHOW_SFX_question.wav": ("SFX_V6/SHOW_question.wav", "질문 카드: '띠링'"),
}


def read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-af", "aresample=48000:resampler=soxr", "-ac", "1",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def loud(x):
    k = int(0.01 * SR)
    fr = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(np.percentile(fr, 95))


def env(t, a, tau, start=0.0):
    x = t - start
    return np.where(x < 0, 0.0, np.where(x < a, x / a, np.exp(-(x - a) / tau)))


def tone(t, f, start=0.0):
    return np.sin(2 * np.pi * f * np.clip(t - start, 0, None)) * (t >= start)


def chirp(t, f0, f1, k):
    f = f1 + (f0 - f1) * np.exp(-t / k)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def lowpass(y, fc):
    X = np.fft.rfft(y)
    f = np.fft.rfftfreq(len(y), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 8), len(y))


def sweep_noise(n, centres, q):
    """Noise through a band-pass whose centre moves along `centres` (overlap-add short FFT filtering)."""
    win, hop = 1024, 256
    x = rng.standard_normal(n + win)
    out, norm, w = np.zeros(n + win), np.zeros(n + win), np.hanning(win)
    f = np.fft.rfftfreq(win, 1 / SR)
    for i in range(0, n, hop):
        c = np.interp(i / n, np.linspace(0, 1, len(centres)), centres)
        g = np.exp(-0.5 * ((f - c) / (c / q)) ** 2)
        out[i:i + win] += np.fft.irfft(np.fft.rfft(x[i:i + win] * w) * g, win) * w
        norm[i:i + win] += w ** 2
    return (out / np.maximum(norm, 1e-6))[:n]


def make(name, dur):
    t = np.arange(int(round(dur * SR))) / SR
    n = len(t)
    T = n / SR
    if name == "SHOW_SFX_pop.wav":
        y = chirp(t, 480, 1300, 0.010) * env(t, 0.002, 0.028) + 0.18 * chirp(t, 960, 2600, 0.010) * env(t, 0.002, 0.018)
        y = lowpass(y, 6000)
    elif name == "SHOW_SFX_sparkle.wav":
        s1 = (tone(t, 1318.5) + 0.6 * tone(t, 1975.5) + 0.22 * tone(t, 1318.5 * 2.76)) * env(t, 0.003, 0.085)
        s2 = (tone(t, 1760, 0.065) + 0.5 * tone(t, 2637, 0.065) + 0.18 * tone(t, 1760 * 2.76, 0.065)) * env(t, 0.003, 0.11, 0.065)
        y = lowpass(s1 + 0.9 * s2, 8000)
    elif name == "SHOW_SFX_whoosh.wav":
        u = t / T
        shape = (u ** 1.3) * (1 - u) ** 1.1
        y = lowpass(sweep_noise(n, [350, 900, 1800, 1300], 1.5) * shape / shape.max(), 4000)
    elif name == "SHOW_SFX_alert.wav":
        def note(f, start, tau):
            return (tone(t, f, start) + 0.1 * tone(t, 2 * f, start) + 0.22 * tone(t, 3 * f, start)) * env(t, 0.004, tau, start)
        y = lowpass(note(784, 0.0, 0.09) + 0.95 * note(587.3, 0.17, 0.13), 5000)
    elif name == "SHOW_SFX_brush.wav":
        u = t / T
        shape = np.where(t < 0.025, t / 0.025, 1.0) * np.exp(-np.clip(t - 0.12, 0, None) / 0.18)
        y = sweep_noise(n, [600, 1400, 2200, 1600, 900], 1.0) * shape
        y = lowpass(y + 0.3 * tone(t, 90) * env(t, 0.003, 0.04) * np.abs(y).max(), 4500)
    elif name == "SHOW_SFX_brush2.wav":
        y = lowpass(sweep_noise(n, [900, 2200, 1400], 1.1) * env(t, 0.012, 0.11), 4500)
    elif name == "SHOW_SFX_question.wav":
        def note(f, start, tau):
            return (tone(t, f, start) + 0.15 * tone(t, 2 * f, start)) * env(t, 0.004, tau, start)
        y = lowpass(note(880, 0.0, 0.09) + note(1174.7, 0.10, 0.14), 7000)
    fade = int(0.015 * SR)   # every tail ends in silence
    y[-fade:] *= np.linspace(1, 0, fade) ** 2
    y[:int(0.0005 * SR)] *= np.linspace(0, 1, int(0.0005 * SR))
    return y


def write(path, y):
    d = (rng.random(len(y)) - rng.random(len(y))) / 32768   # TPDF dither
    s = np.clip(np.round((y + d) * 32767), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.repeat(s, 2).tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    preview = []
    for name, (old_rel, what) in KINDS.items():
        old = read(os.path.join(OLD, old_rel))
        y = make(name, len(old) / SR)
        y *= 10 ** ((loud(old) - loud(y)) / 20)                # same loudness as the old effect
        y *= min(1.0, 0.355 / np.abs(y).max())                 # peak at most -9 dBFS
        write(os.path.join(OUT, name), y)
        print(f"{name:24s} {len(y) / SR:.3f} s (old {len(old) / SR:.3f}), loud {loud(y):.1f} dB (old {loud(old):.1f}), "
              f"peak {20 * np.log10(np.abs(y).max()):.1f} dBFS  {what}")
        gap = np.zeros(int(0.45 * SR))
        preview += [old, gap, y, np.zeros(int(1.0 * SR))]
    write(os.path.join(OUT, "_미리듣기.wav"), np.concatenate(preview))


if __name__ == "__main__":
    main()
