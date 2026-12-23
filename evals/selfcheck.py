#!/usr/bin/env python3
"""Runnable check for reelwright: runs the script on the fixture and asserts the results.

Usage: python3 evals/selfcheck.py   (needs ffmpeg/ffprobe on PATH, like the script itself)
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "reelwright.py"
PHOTOS, MUSIC = HERE / "photos", HERE / "click-8s.wav"


def run(media, out, *extra):
    p = subprocess.run([sys.executable, str(SCRIPT), "--media", str(media), "--out", str(out),
                        "--json", *extra], capture_output=True, text=True, timeout=900)
    assert p.returncode == 0, f"exit {p.returncode} for {extra}:\n{p.stderr}\n{p.stdout}"
    rep = json.loads(p.stdout)
    contact = Path(rep["contact_sheet"])
    assert rep["ok"] is True and rep["gate_failures"] == [], rep["gate_failures"]
    assert (rep["width"], rep["height"]) == (1080, 1920), (rep["width"], rep["height"])
    assert contact.exists() and contact.stat().st_size > 0, contact
    return rep


def make_ffmpeg(ffmpeg, *args):
    subprocess.run([ffmpeg, "-nostdin", "-y", "-hide_banner", "-v", "error", *args],
                   check=True, timeout=120)


def main():
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg and shutil.which("ffprobe"), "ffmpeg/ffprobe not on PATH"
    with tempfile.TemporaryDirectory(prefix="reelwright-selfcheck-") as tmp:
        tmp = Path(tmp)

        # 1. Photos + click track: audio, 8 s, cuts on onsets.
        rep = run(PHOTOS, tmp / "music", "--music", str(MUSIC))
        assert rep["audio"] and rep["audio"]["codec"] == "aac", rep["audio"]
        assert abs(rep["measured_duration"] - 8.0) <= 0.25, rep["measured_duration"]
        assert rep["beat_source"] == "onsets", rep["beat_source"]

        # 2. Silent fallback: no audio, uniform cuts.
        rep = run(PHOTOS, tmp / "silent", "--duration", "6")
        assert rep["audio"] is None, rep["audio"]
        assert rep["beat_source"] == "uniform", rep["beat_source"]

        # 3. Landscape photo with --fit blur --no-zoom (portrait fixture stays cover).
        land = tmp / "landscape"
        land.mkdir()
        make_ffmpeg(ffmpeg, "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=1",
                    "-frames:v", "1", str(land / "wide.png"))
        shutil.copy(PHOTOS / "001.png", land / "tall.png")
        rep = run(land, tmp / "blur", "--fit", "blur", "--no-zoom", "--duration", "3")
        assert rep["fit"] == "blur" and rep["audio"] is None, rep
        assert rep["media_used"] == ["tall.png", "wide.png"], rep["media_used"]

        # 4. Mixed folder: 2 photos + 1.5 s clip, with music; clip is shorter than its scene and loops.
        mix = tmp / "mixed"
        mix.mkdir()
        shutil.copy(PHOTOS / "001.png", mix / "001.png")
        shutil.copy(PHOTOS / "002.png", mix / "002.png")
        make_ffmpeg(ffmpeg, "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30:duration=1.5",
                    "-pix_fmt", "yuv420p", str(mix / "clip.mp4"))
        rep = run(mix, tmp / "mixed-out", "--music", str(MUSIC))
        assert rep["media_used"] == ["001.png", "002.png", "clip.mp4"], rep["media_used"]
        assert rep["audio"] and rep["audio"]["codec"] == "aac", rep["audio"]
        assert abs(rep["measured_duration"] - 8.0) <= 0.25, rep["measured_duration"]
    print("selfcheck ok")


if __name__ == "__main__":
    main()
