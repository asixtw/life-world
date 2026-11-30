"""以現有 ffmpeg 與 /usr/bin/python3 的 NumPy 分析正式核准的 BGM。"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
# 每首抽查兩個樂句共四個落點。拍數從歌曲開頭算起，音高為 MIDI 音符。
MELODY_CUES = {
    "login": [(1, 76), (10, 79), (26, 81), (38.5, 77)],
    "goals": [(1, 78), (10, 81), (26, 83), (38.5, 78)],
    "world": [(1, 81), (10, 79), (26, 84), (38.5, 79)],
}
TEMPO = {"login": 72, "goals": 80, "world": 75}
RATE = 48_000


def analyze(path, loop_samples, bpm, melody_cues):
    """用實際解碼的左右聲道量測；頻譜辨識用兩聲道平均。"""
    import numpy as np

    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path, "-ar", str(RATE), "-ac", "2",
        "-f", "f32le", "-",
    ])
    decoded = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    mix = decoded[:loop_samples].astype(np.float64)
    mono = mix.mean(axis=1)
    power = np.mean(mix**2, axis=1)
    prefix = np.concatenate(([0.0], np.cumsum(power)))
    window = RATE // 10

    def dbfs(power):
        return float(10 * np.log10(max(float(power), 1e-25)))

    def pitches(samples, low, high, count):
        spectrum = np.abs(np.fft.rfft(samples * np.hanning(len(samples))))
        frequencies = np.fft.rfftfreq(len(samples), 1 / RATE)
        peaks = np.flatnonzero((spectrum[1:-1] > spectrum[:-2])
                               & (spectrum[1:-1] > spectrum[2:])) + 1
        in_band = peaks[(frequencies[peaks] >= low) & (frequencies[peaks] < high)]
        strongest = sorted(in_band, key=lambda i: spectrum[i], reverse=True)[:count]
        return [round(69 + 12 * np.log2(frequencies[i] / 440)) for i in strongest]

    length_2s = 2 * RATE
    chord_sets = {
        tuple(sorted({note % 12 for note in pitches(section, 130, 520, 5)}))
        for section in mono[:len(mono) // length_2s * length_2s].reshape(-1, length_2s)
    }
    beat = 60 * RATE / bpm
    roots = [
        pitches(mono[round((6 * bar + 1) * beat):round((6 * bar + 5) * beat)], 48, 126, 1)
        for bar in range(8)
    ]
    melody = [
        pitches(mono[round(at * beat) + RATE // 10:round(at * beat) + RATE * 45 // 100],
                600, 1120, 1)
        for at, _ in melody_cues
    ]
    seam_window = RATE // 50
    return {
        "decoded_samples": len(decoded),
        "rms_dbfs": dbfs(np.mean(power)),
        "peak_dbfs": dbfs(np.max(mix**2)),
        "min_100ms_dbfs": dbfs(np.min((prefix[window:] - prefix[:-window]) / window)),
        "seam_rms_ratio": float(np.sqrt(np.mean(power[-seam_window:]) / np.mean(power[:seam_window]))),
        "seam_jump": float(np.max(np.abs(mix[-1] - mix[0]))),
        "chord_sets": len(chord_sets),
        "roots": roots,
        "melody": melody,
    }


# 系統 Python 只執行分析，pytest 由專案的虛擬環境載入。
if __name__ == "__main__":
    print(json.dumps(analyze(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), json.loads(sys.argv[4]))))
    raise SystemExit


import pytest


@pytest.mark.parametrize("scene", ["login", "goals", "world"])
def test_approved_bgm_is_musical_and_seamless(scene):
    assets = json.loads((ROOT / "app/static/audio-approved.json").read_text())["assets"]
    asset = assets[scene]
    bpm = TEMPO[scene]
    assert asset["approved"] and asset["kind"] == "music"
    assert asset["loop_samples"] == round(8 * 6 * 60 * RATE / bpm)
    assert asset["loop_seconds"] == asset["loop_samples"] / RATE
    assert 32 <= asset["loop_seconds"] <= 48
    assert asset.get("loop_start_seconds", 0) == 0
    path = ROOT / "app" / asset["url"].lstrip("/")
    assert path.suffix == ".m4a" and path.stat().st_size <= 600_000
    cues = MELODY_CUES[scene]
    result = subprocess.run(
        ["/usr/bin/python3", __file__, str(path), str(asset["loop_samples"]), str(bpm),
         json.dumps(cues)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    metrics = json.loads(result.stdout)
    print(scene, metrics)
    assert 0 <= metrics["decoded_samples"] - asset["loop_samples"] < 1024
    assert -20 <= metrics["rms_dbfs"] <= -18
    assert metrics["peak_dbfs"] <= -3
    assert metrics["min_100ms_dbfs"] >= -45
    assert 0.5 <= metrics["seam_rms_ratio"] <= 2
    assert metrics["seam_jump"] < 0.02
    assert metrics["chord_sets"] >= 4
    assert all(len(roots) == 1 for roots in metrics["roots"])
    assert len({roots[0] % 12 for roots in metrics["roots"]}) >= 4
    assert metrics["melody"] == [[note] for _, note in cues]

