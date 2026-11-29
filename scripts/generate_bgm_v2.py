#!/usr/bin/python3
"""用 /usr/bin/python3（系統 NumPy）與 ffmpeg 重製三首原創 AAC 循環。"""
import argparse
from pathlib import Path
import subprocess

import numpy as np


RATE = 48_000
BEATS_PER_BAR = 6

# 每列為低音與四個和聲聲部。各曲用 6/4 拍，分成兩組四小節。
SCORES = {
    "login": {
        "bpm": 72,
        "chords": [
            (36, 55, 60, 64, 71),  # Cmaj7
            (43, 57, 59, 62, 67),  # Gadd9
            (45, 55, 60, 64, 69),  # Am7
            (40, 55, 59, 62, 67),  # Em7
            (41, 53, 57, 60, 64),  # Fmaj7
            (40, 55, 60, 64, 67),  # C/E
            (38, 53, 57, 60, 65),  # Dm7
            (43, 55, 60, 62, 67),  # Gsus4
        ],
        "rhodes": [(0, 0), (1.5, 1), (2.5, 2), (3, 3), (4.5, 2), (5.25, 1)],
        "melody": [
            [(1, 76, 1.3), (2.75, 79, 1.55), (4.75, 76, .8)],
            [(1.5, 74, 1.55), (4, 79, 1.45)],
            [(0.75, 76, 1.1), (2.25, 81, 1.6), (4.5, 79, .85)],
            [(1.5, 76, 2.5)],
            [(0.5, 77, 1.05), (2, 81, 1.8), (4.25, 84, 1.1)],
            [(0.75, 83, 1.25), (2.5, 79, 1.85)],
            [(1, 81, 1.2), (2.5, 77, 1.8), (4.75, 76, .85)],
            [(1, 74, 1.5), (3.5, 72, 1.7)],
        ],
    },
    "goals": {
        "bpm": 80,
        "chords": [
            (38, 57, 61, 62, 66),  # Dmaj7
            (47, 54, 57, 62, 71),  # Bm7
            (43, 55, 59, 62, 66),  # Gmaj7
            (45, 57, 59, 61, 64),  # Aadd9
            (42, 54, 57, 61, 64),  # F#m7
            (43, 54, 55, 59, 62),  # Gmaj7
            (40, 55, 59, 62, 64),  # Em7
            (45, 54, 57, 61, 64),  # A6
        ],
        "rhodes": [(0, 0), (0.75, 1), (2, 2), (3.25, 1), (4, 3), (5, 2)],
        "melody": [
            [(1, 78, 1), (2.25, 81, 1.05), (3.75, 85, 1.4)],
            [(0.5, 83, .9), (2, 78, 1.1), (4, 81, 1.35)],
            [(1, 79, 1.55), (3, 78, 1.7)],
            [(1.5, 76, 2.5)],
            [(0.5, 81, .8), (2, 83, 1.25), (3.75, 85, 1.55)],
            [(0.5, 86, 1.25), (2.25, 83, 1.2), (4, 81, 1.25)],
            [(0.75, 79, 1.3), (2.5, 78, 1.6), (4.75, 76, .85)],
            [(1, 73, 1.8), (3.75, 76, 1.5)],
        ],
    },
    "world": {
        "bpm": 75,
        "chords": [
            (41, 53, 57, 60, 64),  # Fmaj7
            (40, 55, 59, 62, 64),  # Em7
            (38, 53, 57, 60, 65),  # Dm7
            (36, 55, 59, 60, 64),  # Cmaj7
            (41, 53, 57, 60, 64),  # Fmaj7
            (43, 55, 59, 62, 64),  # G6
            (40, 55, 59, 62, 67),  # Em7
            (45, 55, 60, 64, 69),  # Am7
        ],
        "rhodes": [(0, 0), (1, 2), (2.25, 1), (3, 3), (4.75, 2)],
        "melody": [
            [(1, 81, 1.5), (3.25, 79, .9), (4.5, 76, 1)],
            [(1.5, 76, 1.65), (4, 79, 1.2)],
            [(0.75, 77, 1.4), (2.5, 81, 1.45), (4.75, 84, .8)],
            [(1, 83, 1.5), (3.5, 79, 1.8)],
            [(0.5, 81, 1), (2, 84, 1.65), (4.25, 86, 1.05)],
            [(0.75, 84, 1.3), (2.5, 81, 1.55), (4.5, 79, 1)],
            [(0.75, 76, 1.35), (2.5, 79, 1.55), (4.75, 76, .75)],
            [(1, 72, 1.3), (2.75, 71, .85), (4, 69, 1.55)],
        ],
    },
}


def envelope(t, attack, held, release):
    rise = .5 - .5 * np.cos(np.pi * np.minimum(t / attack, 1))
    fall = .5 + .5 * np.cos(np.pi * np.clip((t - held) / release, 0, 1))
    return rise * fall


def add_voice(mix, start, held, note, voice, level, pan=0):
    """各音保留自己的自然尾韻，跨循環的尾韻直接疊回開頭。"""
    attack, release = {
        "rhodes": (.024, .56), "pad": (.68, .87),
        "bass": (.12, .51), "melody": (.08, .43),
    }[voice]
    t = np.arange(round((held + release) * RATE)) / RATE
    frequency = 440 * 2 ** ((note - 69) / 12)
    phase = 2 * np.pi * frequency * t
    if voice == "rhodes":
        bell = (.55 * np.exp(-t / .22) + .13) * np.sin(2 * phase)
        tone = np.sin(phase + bell) + .12 * np.sin(2 * phase)
        tone *= np.exp(-t / .86) * (1 + .10 * np.sin(2 * np.pi * 3.8 * t))
    elif voice == "pad":
        # 對各振盪器套用單極低通的幅度與相位響應，讓微失諧的長音保持柔和。
        tone = np.zeros_like(t)
        for ratio, amplitude in [(1, .53), (2 ** (-6 / 1200), .235), (2 ** (6 / 1200), .235),
                                 (2, .15), (3, .04)]:
            response = 1 / (1 + 1j * frequency * ratio / 680)
            decay = np.exp(-t / 1.8) if ratio >= 2 else 1
            tone += amplitude * abs(response) * np.sin(ratio * phase + np.angle(response)) * decay
    elif voice == "bass":
        tone = np.sin(phase) - .045 * np.sin(3 * phase)
    else:
        vibrato = .13 * np.sin(2 * np.pi * 4.6 * t) * np.minimum(t / .35, 1)
        tone = np.sin(phase + vibrato) + .15 * np.exp(-t / .45) * np.sin(2 * phase)
        tone *= .68 + .32 * np.exp(-t / .63)
    signal = level * tone * envelope(t, attack, held, release)
    stereo = signal[:, None] * np.sqrt([(1 - pan) / 2, (1 + pan) / 2])
    first = min(len(stereo), len(mix) - start)
    mix[start:start + first] += stereo[:first]
    mix[:len(stereo) - first] += stereo[first:]


def render(score):
    beat = 60 / score["bpm"]
    samples = round(len(score["chords"]) * BEATS_PER_BAR * beat * RATE)
    dry = np.zeros((samples, 2))
    for bar, (bass, *chord) in enumerate(score["chords"]):
        at = bar * BEATS_PER_BAR
        start = round(at * beat * RATE)
        add_voice(dry, start, 5.75 * beat, bass, "bass", .16)
        for note, pan in zip(chord, [-.56, .49, -.29, .38]):
            add_voice(dry, start, 5.9 * beat, note, "pad", .05, pan)
        for index, (offset, degree) in enumerate(score["rhodes"]):
            note = chord[degree]
            accent = [.17, .12, .135, .15, .115, .10][index]
            add_voice(dry, round((at + offset) * beat * RATE),
                      .66 * beat, note, "rhodes", accent, [-.32, .16, .32, -.14][degree])
        for offset, note, beats in score["melody"][bar]:
            add_voice(dry, round((at + offset) * beat * RATE),
                      beats * beat, note, "melody", .165, .1)

    # 三組錯開的梳狀回聲交替送往左右聲道。環狀位移讓混響跨過接點。
    mix = dry.copy()
    for delay, level, feedback in [(0.047, .075, .6), (0.071, .063, .62), (0.113, .052, .64)]:
        for tap in range(1, 12):
            source = dry[:, ::-1] if tap % 2 else dry
            mix += np.roll(source, round(RATE * delay * tap), axis=0) * level * feedback ** (tap - 1)
    mix *= 10 ** (-19 / 20) / np.sqrt(np.mean(mix**2))
    # 在第一拍之前的延音中找左右聲道都接近過零的接點，減少 AAC 邊界誤差。
    # 只旋轉原本的週期 PCM，保留接點前後完整波形及混響。
    end = mix[-round(.12 * RATE):]
    window = RATE // 50
    candidates = np.arange(round(.025 * RATE), round(.08 * RATE))
    energy = np.concatenate(([0.0], np.cumsum(np.sum(end**2, axis=1))))
    balance = (energy[candidates] - energy[candidates - window]) / (
        energy[candidates + window] - energy[candidates])
    candidates = candidates[(balance > .72) & (balance < 1.32)]
    point = candidates[np.argmin(np.max(np.abs(end[candidates]), axis=1))]
    return np.roll(mix, len(end) - point, axis=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("app/static/audio"))
    output = parser.parse_args().output_dir
    output.mkdir(parents=True, exist_ok=True)
    for scene, score in SCORES.items():
        mix = render(score)
        path = output / f"{scene}-v2.m4a"
        # FFmpeg 在 MP4 edit list 記錄 priming。高精度 timescale 保留原始 PCM 樣本邊界。
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", "2",
            "-i", "pipe:0", "-c:a", "aac", "-b:a", "104k", "-movie_timescale", str(RATE),
            "-movflags", "+faststart", str(path),
        ], input=mix.astype("<f4").tobytes(), check=True)
        print(f"{path}: {len(mix)} samples, {len(mix) / RATE:g} s, {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
