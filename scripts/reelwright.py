#!/usr/bin/env python3
"""reelwright — photos + one music track -> local vertical 1080x1920 MP4.

Stdlib only; needs ffmpeg and ffprobe on PATH. Exit codes: 0 ok, 1 gate failed,
2 usage/runtime error.
"""
import argparse
import array
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

W, H = 1080, 1920
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
CLIP_EXT = {".mp4", ".mov", ".webm", ".m4v"}
HEIC_EXT = {".heic", ".heif"}
SR, WIN, HOP = 22050, 1024, 512
SCENE_TIMEOUT, MUX_TIMEOUT = 300, 300


def die(msg):
    print(f"reelwright: {msg}", file=sys.stderr)
    sys.exit(2)


def run(cmd, timeout, cwd=None):
    """Run a command (list argv, never a shell); raise RuntimeError with stderr tail on failure."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"timed out after {timeout}s: {cmd[0]} ... {cmd[-1]}")
    if p.returncode != 0:
        tail = "\n".join(p.stderr.strip().splitlines()[-8:])
        raise RuntimeError(f"{Path(cmd[0]).name} exited {p.returncode}:\n{tail}")
    return p.stdout


def probe_json(ffprobe, path):
    out = run([ffprobe, "-v", "error", "-print_format", "json", "-show_format",
               "-show_streams", str(path)], 60)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        raise RuntimeError(f"ffprobe returned unreadable JSON for {path}")


def media_duration(info):
    for src in [s.get("duration") for s in info.get("streams", [])] + [info.get("format", {}).get("duration")]:
        if src not in (None, "N/A"):
            return float(src)
    return 0.0


def onsets_from_pcm(samples):
    """Energy-onset picker: RMS per window, positive flux, median+MAD threshold, refractory 150 ms."""
    frames = len(samples) // HOP
    rms = []
    for k in range(frames):
        start = k * HOP
        seg = samples[start:start + WIN]
        if len(seg) < WIN:
            break
        rms.append(math.sqrt(sum(v * v for v in seg) / WIN) / 32768.0)
    if len(rms) < 3:
        return []
    flux = [0.0] + [max(0.0, rms[i] - rms[i - 1]) for i in range(1, len(rms))]
    med = statistics.median(flux)
    mad = statistics.median(abs(x - med) for x in flux)
    threshold = max(med + 1.5 * 1.4826 * mad, 0.008)
    peaks = [(flux[i], i * HOP / SR) for i in range(1, len(flux) - 1)
             if flux[i] > threshold and flux[i] >= flux[i - 1] and flux[i] > flux[i + 1]]
    kept = []
    for _, t in sorted(peaks, key=lambda p: -p[0]):
        if all(abs(t - k) >= 0.15 for k in kept):
            kept.append(t)
    return sorted(kept)


def detect_onsets(ffmpeg, music, target):
    # ponytail: naive energy-onset picker; swap for librosa (or a spectral-flux/beat tracker) if cuts feel off.
    try:
        p = subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-i", str(music),
                            "-t", f"{target:.3f}", "-vn", "-ac", "1", "-ar", str(SR),
                            "-f", "s16le", "-"], capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError("audio decode timed out")
    if p.returncode != 0:
        tail = "\n".join(p.stderr.decode("utf-8", "replace").strip().splitlines()[-4:])
        raise RuntimeError(f"could not decode music for beat detection:\n{tail}")
    samples = array.array("h")
    samples.frombytes(p.stdout[: len(p.stdout) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    return onsets_from_pcm(samples)


def snap_cuts(onsets, total, n, tol=0.45, min_scene=0.6):
    """Pick n-1 onsets nearest to i*total/n; None if any slot cannot be filled cleanly."""
    if n < 2 or not onsets:
        return None
    cuts, prev = [], 0.0
    for i in range(1, n):
        want = i * total / n
        lo = max(prev + min_scene, want - tol)
        hi = min(want + tol, total - (n - i) * min_scene)
        options = [t for t in onsets if lo <= t <= hi]
        if not options:
            return None
        prev = min(options, key=lambda o: abs(o - want))
        cuts.append(prev)
    return cuts


def ffmpeg_sync_flags(ffmpeg):
    """-fps_mode cfr exists in ffmpeg >= 5.1; 4.x (Ubuntu 22.04 and older) only knows -vsync cfr."""
    first = ""
    try:
        p = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=30)
        first = (p.stdout.splitlines() or [""])[0]
    except (OSError, subprocess.TimeoutExpired):
        pass
    m = re.search(r"ffmpeg version\s+n?(\d+)\.(\d+)", first)
    old = bool(m) and (int(m.group(1)), int(m.group(2))) < (5, 1)
    return ["-vsync", "cfr"] if old else ["-fps_mode", "cfr"]


def render_scene(ffmpeg, media, out, frames, fps, crf, zoom, index, blur, sync, clip_dur=None):
    dur = frames / fps
    if blur:
        # Blurred cover fill behind the whole photo, so landscape/square shots keep their edges.
        vf = ("[0:v]split=2[bg][fg];"
              f"[bg]scale=270:480:force_original_aspect_ratio=increase:flags=lanczos,crop=270:480,"
              f"boxblur=luma_radius=12:luma_power=2,scale={W}:{H}:flags=lanczos[bgb];"
              f"[fg]scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,setsar=1[fgs];"
              "[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,")
    else:
        vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={W}:{H},setsar=1,")
    cmd = [ffmpeg, "-nostdin", "-y", "-hide_banner", "-v", "error"]
    if clip_dur is not None:
        # Clip: play it (loop if shorter than the scene), no zoompan; its own audio is dropped.
        if clip_dur < dur - 0.01:
            cmd += ["-stream_loop", "-1"]
        vf += f"fps={fps},format=yuv420p[out]"
        cmd += ["-t", f"{dur:.6f}", "-i", str(media), "-filter_complex", vf, "-map", "[out]"]
    elif zoom:
        last = max(frames - 1, 1)
        z = f"1+0.12*on/{last}" if index % 2 == 0 else f"1.12-0.12*on/{last}"
        vf += (f"scale={2 * W}:{2 * H}:flags=lanczos,"
               f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
               f"d={frames}:s={W}x{H}:fps={fps},setsar=1,format=yuv420p[out]")
        cmd += ["-i", str(media), "-filter_complex", vf, "-map", "[out]"]
    else:
        # One still frame in, no zoompan: loop the image so there is something to cut N frames from.
        vf += "format=yuv420p[out]"
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", str(media),
                "-filter_complex", vf, "-map", "[out]"]
    cmd += ["-frames:v", str(frames), "-r", str(fps), *sync, "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), str(out)]
    run(cmd, SCENE_TIMEOUT)


def render_scene_safe(ffmpeg, media, out, frames, fps, crf, zoom, index, blur, sync, clip_dur=None):
    try:
        render_scene(ffmpeg, media, out, frames, fps, crf, zoom, index, blur, sync, clip_dur)
    except RuntimeError as e:
        raise RuntimeError(f"scene {index + 1} ({media.name}): {e}")


def assemble(ffmpeg, scenes, target, music, music_dur, out, workdir):
    concat = workdir / "scenes.ffconcat"
    text = "ffconcat version 1.0\n" + "".join(f"file '{s.name}'\n" for s in scenes)
    concat.write_bytes(text.encode("ascii"))
    cmd = [ffmpeg, "-nostdin", "-y", "-hide_banner", "-v", "error",
           "-f", "concat", "-safe", "0", "-i", str(concat)]
    if music:
        if music_dur < target:
            cmd += ["-stream_loop", "-1"]
        fade_in, fade_out = min(0.3, target / 4), min(0.5, target / 4)
        af = (f"loudnorm=I=-14:TP=-1.0:LRA=11,aresample=48000,"
              f"afade=t=in:st=0:d={fade_in:.3f},afade=t=out:st={target - fade_out:.3f}:d={fade_out:.3f}")
        cmd += ["-i", str(music), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
    else:
        cmd += ["-map", "0:v:0", "-c:v", "copy", "-an"]
    cmd += ["-t", f"{target:.3f}", "-movflags", "+faststart", str(out)]
    run(cmd, MUX_TIMEOUT, cwd=workdir)


def make_contact(ffmpeg, video, target, out):
    vf = (f"fps={10.0 / target:.6f},scale=270:480:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad=270:480:(ow-iw)/2:(oh-ih)/2,tile=5x2")
    run([ffmpeg, "-nostdin", "-y", "-hide_banner", "-v", "error", "-i", str(video),
         "-vf", vf, "-frames:v", "1", "-q:v", "3", str(out)], 120)


def parse_rate(text):
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        return 0.0


def build_report(info, target, fps, music_expected, video, contact):
    failures, streams = [], info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt_dur = float(info.get("format", {}).get("duration") or 0)
    meas = fmt_dur or (float(v.get("duration") or 0) if v else 0.0)
    measured_fps = parse_rate(v.get("avg_frame_rate", "0/0")) if v else 0.0
    vdur = float(v.get("duration") or 0) if v else 0.0
    adur = float(a.get("duration") or 0) if a else 0.0
    if not v:
        failures.append("no video stream")
    else:
        if v.get("codec_name") != "h264":
            failures.append(f"video codec is {v.get('codec_name')}, expected h264")
        if v.get("pix_fmt") != "yuv420p":
            failures.append(f"pix_fmt is {v.get('pix_fmt')}, expected yuv420p")
        if (v.get("width"), v.get("height")) != (W, H):
            failures.append(f"resolution is {v.get('width')}x{v.get('height')}, expected {W}x{H}")
        if abs(measured_fps - fps) > 0.05:
            failures.append(f"fps is {measured_fps:.3f}, expected {fps}")
    if abs(meas - target) > 0.25:
        failures.append(f"duration {meas:.3f}s is more than 0.25s from target {target:.3f}s")
    if music_expected:
        if not a:
            failures.append("music was given but the output has no audio stream")
        else:
            if a.get("codec_name") != "aac":
                failures.append(f"audio codec is {a.get('codec_name')}, expected aac")
            if int(a.get("sample_rate") or 0) != 48000:
                failures.append(f"audio sample rate is {a.get('sample_rate')}, expected 48000")
            if int(a.get("channels") or 0) != 2:
                failures.append(f"audio channels is {a.get('channels')}, expected 2")
            if abs(vdur - adur) > 0.1:
                failures.append(f"A/V duration gap {abs(vdur - adur):.3f}s exceeds 0.1s")
    elif a:
        failures.append("no music was given but the output has an audio stream")
    if not contact.exists() or contact.stat().st_size == 0:
        failures.append("contact sheet missing or empty")
    audio = None
    if a:
        audio = {"codec": a.get("codec_name"), "sample_rate": int(a.get("sample_rate") or 0),
                 "channels": int(a.get("channels") or 0)}
    return {
        "ok": not failures,
        "gate_failures": failures,
        "target_duration": round(target, 3),
        "measured_duration": round(meas, 3),
        "width": int(v["width"]) if v else None,
        "height": int(v["height"]) if v else None,
        "fps": round(measured_fps, 3),
        "pix_fmt": v.get("pix_fmt") if v else None,
        "audio": audio,
        "cuts": [],
        "beat_source": None,
        "fit": "cover",
        "output": str(video.resolve()),
        "contact_sheet": str(contact.resolve()),
        "media_used": [],
    }


def parse_args():
    ap = argparse.ArgumentParser(
        prog="reelwright.py",
        description="Turn a folder of photos and short video clips plus an optional music track into a "
                    "local vertical 1080x1920 H.264/AAC MP4, plus contact.jpg and report.json. "
                    "Assets are used in filename order, one scene each; clip audio is ignored. "
                    "Non-portrait assets are center-cropped with --fit cover or shown whole over a "
                    "blurred fill with --fit blur.",
        epilog="examples:\n"
               "  python3 scripts/reelwright.py --media evals/photos --music evals/click-8s.wav --out reel-out\n"
               "  python3 scripts/reelwright.py --media my-photos-and-clips --duration 12 --fit blur\n"
               "on Windows use `python` instead of `python3`.\n"
               "exit codes: 0 ok, 1 output failed the ffprobe gate, 2 usage or runtime error.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--media", required=True,
                    help="folder of photos (.jpg/.jpeg/.png/.webp) and short clips (.mp4/.mov/.webm/.m4v), "
                         "sorted by name together; .heic/.heif are skipped")
    ap.add_argument("--music", help="audio file to lay under the reel (decoded by ffmpeg)")
    ap.add_argument("--out", default="reel-out", help="output folder (default: ./reel-out)")
    ap.add_argument("--duration", type=float, help="target seconds; default: min(music length rounded down, 30) "
                                                   "with music, 15 without. Longer than the music loops it.")
    ap.add_argument("--fps", type=int, default=30, help="frames per second (default: 30)")
    ap.add_argument("--crf", type=int, default=20, help="x264 quality, lower is better (default: 20)")
    ap.add_argument("--fit", choices=("cover", "blur"), default="cover",
                    help="how non-portrait photos fill 1080x1920: cover center-crops (default), "
                         "blur shows the whole photo centered over a blurred copy of itself")
    ap.add_argument("--no-zoom", action="store_true", help="disable the 1.0<->1.12 slow zoom; faster renders")
    ap.add_argument("--json", action="store_true", help="print the report as JSON on stdout")
    return ap.parse_args()


def main():
    args = parse_args()
    if args.fps <= 0:
        die("--fps must be positive")
    if not 1 <= args.crf <= 51:
        die("--crf must be between 1 and 51")
    if args.duration is not None and args.duration <= 0:
        die("--duration must be positive")

    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        if sys.platform == "win32":
            hint = "winget install Gyan.FFmpeg"
        elif sys.platform == "darwin":
            hint = "brew install ffmpeg"
        else:
            hint = "sudo apt install ffmpeg (or your distro's package manager)"
        die(f"{' and '.join(missing)} not found on PATH. Install ffmpeg (it ships ffprobe), reopen "
            f"the terminal: {hint} ; more at https://ffmpeg.org/download.html")
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")

    media = Path(args.media).resolve()
    if not media.is_dir():
        die(f"--media is not a folder: {media}")
    files = [p for p in media.iterdir() if p.is_file()]
    assets = sorted((p for p in files if p.suffix.lower() in PHOTO_EXT | CLIP_EXT), key=lambda p: p.name)
    heic = [p for p in files if p.suffix.lower() in HEIC_EXT]
    if heic and not assets:
        die(f"{media} contains only HEIC/HEIF photos ({len(heic)} file(s)), which reelwright cannot read. "
            "Convert them to JPEG or PNG first (macOS: sips -s format jpeg IMG_0001.heic --out IMG_0001.jpg ; "
            "Windows: Photos app or any HEIC converter) and rerun.")
    if heic:
        print(f"reelwright: warning: skipping {len(heic)} HEIC/HEIF file(s) in {media} — HEIC is not supported; "
              "convert them to JPEG or PNG to use them.", file=sys.stderr)
    if not assets:
        die(f"no photos (.jpg/.jpeg/.png/.webp) or clips (.mp4/.mov/.webm/.m4v) in {media}")
    music = Path(args.music).resolve() if args.music else None
    if music and not music.is_file():
        die(f"--music file not found: {music}")

    try:
        clip_durs, blur_flags = {}, []
        for p in assets:
            info = probe_json(ffprobe, p)
            v0 = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
            if not v0:
                die(f"{p.name}: no video stream found — a clip must contain video (photo or clip is unreadable)")
            if p.suffix.lower() in CLIP_EXT:
                clip_durs[p] = media_duration(info)
            w, h = int(v0.get("width") or 0), int(v0.get("height") or 0)
            if any(abs(int(float(sd.get("rotation", 0)))) % 180 == 90 for sd in v0.get("side_data_list", [])):
                w, h = h, w  # phone clips store rotation as metadata; ffmpeg autorotates on decode
            blur_flags.append(args.fit == "blur" and h <= w)

        music_dur = 0.0
        if music:
            music_dur = media_duration(probe_json(ffprobe, music))
            if music_dur <= 0:
                die(f"could not read duration of {music}; is it an audio file?")
            target = args.duration if args.duration is not None else min(math.floor(music_dur + 1e-6) or music_dur, 30.0)
        else:
            target = args.duration if args.duration is not None else 15.0

        cuts, beat_source = [], "uniform"
        if music:
            onsets = detect_onsets(ffmpeg, music, target)
            snapped = snap_cuts(onsets, target, len(assets))
            if snapped:
                cuts, beat_source = snapped, "onsets"
        if not cuts:
            cuts = [i * target / len(assets) for i in range(1, len(assets))]

        bounds = [0.0] + cuts + [target]
        scene_frames = [round(bounds[i + 1] * args.fps) - round(bounds[i] * args.fps)
                        for i in range(len(assets))]
        sync = ffmpeg_sync_flags(ffmpeg)

        out_dir = Path(args.out).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        video, contact, report_path = out_dir / "reel.mp4", out_dir / "contact.jpg", out_dir / "report.json"
        workdir = Path(tempfile.mkdtemp(prefix="reelwright-"))
        scenes = [workdir / f"scene_{i:02d}.mp4" for i in range(len(assets))]
        try:
            for i, (asset, scene, frames) in enumerate(zip(assets, scenes, scene_frames)):
                render_scene_safe(ffmpeg, asset, scene, frames, args.fps, args.crf, not args.no_zoom, i,
                                  blur_flags[i], sync, clip_durs.get(asset))
            assemble(ffmpeg, scenes, target, music, music_dur, video, workdir)
            make_contact(ffmpeg, video, target, contact)
            report = build_report(probe_json(ffprobe, video), target, args.fps, bool(music), video, contact)
        except RuntimeError as e:
            die(f"{e}\nscene files kept for inspection in {workdir}")
        report["cuts"] = [round(c, 3) for c in cuts]
        report["beat_source"] = beat_source
        report["fit"] = args.fit
        report["media_used"] = [p.name for p in assets]
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if report["ok"]:
            shutil.rmtree(workdir, ignore_errors=True)
    except RuntimeError as e:
        die(str(e))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        verdict = "ok" if report["ok"] else "GATE FAILED"
        audio = report["audio"]
        audio_txt = f"{audio['codec']} {audio['sample_rate']} Hz {audio['channels']}ch" if audio else "none"
        print(f"reelwright: {verdict} — {report['width']}x{report['height']} {report['pix_fmt']} h264 "
              f"@ {report['fps']} fps, {report['measured_duration']}s (target {report['target_duration']}s), "
              f"audio: {audio_txt}")
        print(f"cuts ({beat_source}): {', '.join(f'{c:.2f}s' for c in report['cuts']) or 'none'}")
        print(f"media:  {', '.join(report['media_used'])}  (fit: {args.fit})")
        print(f"video:   {report['output']}")
        print(f"contact: {report['contact_sheet']}  <- open it and look at every cell before shipping")
        print(f"report:  {report_path.resolve()}")
        for f in report["gate_failures"]:
            print(f"  - {f}")
    sys.exit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
