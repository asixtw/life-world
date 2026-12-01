"""以 FFmpeg 解碼核准循環，驗證容器長度、AAC 填充、響度與接點。"""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
RATE = 48_000
LOOP_SAMPLES = {"login": 1_827_840, "world": 1_728_000, "journal": 2_158_080, "memory": 1_862_400}


def analyze(path, loop_samples):
    """以核准長度裁切 PCM，排除 AAC 尾端填充後量測。"""
    import numpy as np

    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-"])
    decoded = np.frombuffer(raw, dtype="<f4").reshape(-1, 2)
    loop = decoded[:loop_samples]
    # 保留接點的瞬時檢查，以半秒能量比較較慢的音樂動態。
    edge = RATE // 2
    nearby = np.concatenate((loop[:RATE // 4], loop[-RATE // 4:]))
    step_limit = max(.005, float(np.percentile(np.abs(np.diff(nearby, axis=0)), 99.9)) * 1.3)
    ebur128 = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-f", "f32le", "-ar", str(RATE),
        "-ac", "2", "-i", "-", "-af", "ebur128=peak=true", "-f", "null", "-",
    ], input=loop.tobytes(), capture_output=True, check=True, timeout=30)
    summary = ebur128.stderr.decode().rsplit("Summary:", 1)[1]
    return {
        "decoded_samples": len(decoded),
        "seam_jump": float(np.max(np.abs(loop[-1] - loop[0]))),
        "seam_limit": step_limit,
        "seam_rms_ratio": float(np.sqrt(np.mean(loop[-edge:] ** 2) / np.mean(loop[:edge] ** 2))),
        "lufs": float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary)[1]),
        "true_peak": float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)[1]),
    }


# 專案 venv 負責 pytest，系統 Python 提供既有 NumPy 分析環境。
if __name__ == "__main__":
    print(json.dumps(analyze(sys.argv[1], int(sys.argv[2]))))
    raise SystemExit


import pytest


@pytest.mark.parametrize("scene,loop_samples", LOOP_SAMPLES.items())
def test_approved_bgm_has_consistent_loop_and_loudness(scene, loop_samples):
    assets = json.loads((ROOT / "app/static/audio-approved.json").read_text())["assets"]
    asset = assets[scene]
    assert asset["approved"] and asset["kind"] == "music"
    assert asset["url"] == f"/static/audio/{scene}-ai-v1.m4a"
    assert asset["loop_samples"] == loop_samples
    assert asset["loop_seconds"] == loop_samples / RATE
    assert asset["loop_start_seconds"] == 0
    path = ROOT / "app" / asset["url"].lstrip("/")
    assert path.stat().st_size <= 1_000_000
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels,duration_ts,time_base",
        "-of", "json", path,
    ]))
    assert probe["streams"] == [{
        "codec_name": "aac", "sample_rate": str(RATE), "channels": 2,
        "duration_ts": loop_samples, "time_base": f"1/{RATE}",
    }]
    result = subprocess.run(
        ["/usr/bin/python3", __file__, str(path), str(loop_samples)],
        check=True, capture_output=True, text=True, timeout=30,
    )
    metrics = json.loads(result.stdout)
    assert 0 <= metrics["decoded_samples"] - loop_samples < 1024
    assert metrics["lufs"] == pytest.approx(-22, abs=1)
    assert metrics["true_peak"] <= -3
    assert 0.5 <= metrics["seam_rms_ratio"] <= 2
    assert metrics["seam_jump"] <= min(0.02, metrics["seam_limit"])
