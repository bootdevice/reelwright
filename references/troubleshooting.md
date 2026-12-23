# Troubleshooting

The script speaks in exit codes: `0` ok, `1` the output failed the ffprobe gate, `2` bad input, missing tool or a crashed render. Read the last lines of stderr first; they name the cause.

## Missing ffmpeg or ffprobe

```
reelwright: ffmpeg and ffprobe not found on PATH. Install ffmpeg ...
```

Exit code 2. Install ffmpeg (it ships ffprobe) and reopen the terminal so `PATH` refreshes:

- macOS: `brew install ffmpeg`
- Debian/Ubuntu: `sudo apt install ffmpeg`
- Windows: `winget install Gyan.FFmpeg`
- Anything else: a build from ffmpeg.org, or a static build placed in a folder that is on `PATH`.

Check with `ffmpeg -version` and `ffprobe -version`. No admin rights? Download a static build and prepend its folder to `PATH` for the session.

## Old ffmpeg

ffmpeg 4.x (Ubuntu 22.04's default, older Docker images) has no `-fps_mode`. The script reads the first line of `ffmpeg -version` and switches to `-vsync cfr` below 5.1 automatically — no flag needed. If a render still fails with "Unrecognized option" or "No such filter", run `ffmpeg -version` and check you are not mixing two installs on `PATH`; a build lacking `libx264` or `aac` cannot encode, so install a full build.

## python vs python3

All docs say `python3`. On Windows Python is usually `python` or `py`; on some Linux images only `python3` exists. The script uses only the standard library, so any Python 3.10+ works. If the shell says `python3: command not found`, try `python --version` or `py --version`.

## HEIC and HEIF photos

HEIC is not supported. `--media` may contain other assets and `.heic/.heif` files: the script skips them and prints a warning on stderr. If they are the only files in the folder, it exits 2.

Convert first, for example `sips -s format jpeg IMG_0001.heic --out IMG_0001.jpg` on macOS, the Photos app's export on Windows, or any HEIC-to-JPEG converter. Rename the results into the order you want.

## Empty folder, wrong type, unreadable file

- `no photos (...) or clips (...) in <dir>` (exit 2) — wrong folder, only unsupported files, or files nested in subfolders (the script does not recurse).
- `NAME: no video stream found` (exit 2) — an `.mp4/.mov/.webm/.m4v` that has only audio, or a photo that is really something else. Re-export or remove it.
- `--media is not a folder` / `--music file not found` — check the path; quote paths with spaces.
- `could not read duration of ...` — the music file is corrupt or not audio. Try playing it, or re-encode: `ffmpeg -i in.m4a -c:a pcm_s16le out.wav`.
- `ffprobe exited ...` or `ffmpeg exited ...` — the stderr tail names the file; open it in a player to confirm it is intact.

## Clips: VFR, rotation, HDR, codec

- **Variable frame rate (phone exports, screen recordings):** handled. The filter chain includes `fps=<fps>` and the encoder gets CFR sync flags, so VFR clips come out at the target frame rate. If motion looks stuttery, the source itself is uneven; that is not a gate failure.
- **Rotated phone clips:** the script reads stream rotation metadata to decide `cover` vs `blur`, and ffmpeg autorotates on decode, so portrait clips are treated as portrait. A landscape clip with a 90° flag renders upright.
- **HDR / HLG / 10-bit clips and HEIC-converted HDR photos:** the pipeline encodes 8-bit `yuv420p` SDR without tone mapping. Colors may look washed out or flat, and log footage looks grey. Pre-convert to SDR 8-bit, e.g. `ffmpeg -i hdr.mov -vf "zscale=t=linear:npl=100,tonemap=hable,zscale=p=bt709:t=bt709:m=bt709,format=yuv420p" -c:v libx264 -crf 18 -an sdr.mp4`, or use another clip.
- **Exotic codecs (ProRes, DNxHD, AV1 in unusual containers):** the script reads what your ffmpeg can decode. If ffmpeg can play the file, the script can render it; if not, transcode to H.264 MP4 first.
- **Clip is longer than its scene:** it is cut at the scene boundary, starting from the clip's beginning. **Clip is shorter:** it loops, with a visible jump back to the start.
- **Clip audio:** always dropped. The reel has one soundtrack: `--music`.
- **Clip shows black at the start:** many phone clips fade in. Trim the start externally or start the clip later with `ffmpeg -ss` and save the result as the asset.

## Slow render

- Each photo scene with zoom is encoded from one frame through a 2160×3840 `zoompan`; on a weak laptop 30–60 frames per scene can take a few seconds.
- Fastest: `--no-zoom --fps 24 --crf 24`. Clips are never zoomed, so they are already cheaper.
- Long reels: `--duration` shorter, or lower `--crf` quality (higher number). Delete `reel-out/` between runs if disk space is tight.
- A timed-out scene or mux (300 s) raises an error naming the asset; the temp folder with finished scene files is kept and printed so you can inspect it.

## Gate failed (exit 1)

`report.json` still gets written, with `ok: false` and `gate_failures` listing each mismatch, e.g. duration 7.6 s vs target 8.0 s, or an A/V gap over 0.1 s. Common causes: a clip or image with odd timestamps, `--duration` shorter than one frame, or disk full while writing. Re-run with a clean `--out` folder; if it repeats, send `report.json` and the stderr output.

## The reel passes the gate but looks wrong

The gate only checks the container and streams. Open `contact.jpg`, compare with the list in `film-craft.md`, fix the folder, and rerun. Never ship on exit code alone.
