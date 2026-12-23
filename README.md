# reelwright

A folder of photos and short video clips plus a song become a 1080×1920 MP4 whose cuts land on the beat, with a contact sheet to look at and a measured report to trust. Local, free, no API keys.

![contact sheet](docs/demo-contact.jpg)

The fixture reel rendered by the script: [docs/demo-reel.mp4](docs/demo-reel.mp4) — 8 s, four photos, one click per second.

```bash
python3 scripts/reelwright.py --media evals/photos --music evals/click-8s.wav --out reel-out
```

On Windows use `python` (or `py`) instead of `python3`.

## Requirements

- Python 3.10+ (standard library only, nothing to `pip install`)
- `ffmpeg` and `ffprobe` on `PATH`: `brew install ffmpeg` (macOS), `sudo apt install ffmpeg` (Debian/Ubuntu), `winget install Gyan.FFmpeg` (Windows), or any build from ffmpeg.org. ffmpeg 4.x works too: below 5.1 the script uses `-vsync cfr` instead of `-fps_mode cfr`.

## Install

```bash
npx skills add bootdevice/reelwright
```

Or copy this folder into your agent's skills directory. The entry point is `scripts/reelwright.py`; `SKILL.md` tells the agent how to use it and which reference to read when.

## Usage

```bash
python3 scripts/reelwright.py --media <dir> --music <file> [--out <dir>]
    [--duration <sec>] [--fps 30] [--crf 20] [--fit cover|blur] [--no-zoom] [--json]
```

- `--media` — folder of photos (`.jpg/.jpeg/.png/.webp`) and short clips (`.mp4/.mov/.webm/.m4v`), taken together in filename order, one scene per asset. Clip audio is ignored; HEIC/HEIF files are skipped with a warning.
- `--music` — optional; omit it for a silent reel. Default length is the music rounded down, capped at 30 s; `--duration` overrides and loops shorter music. Music gets a 0.3 s fade-in and 0.5 s fade-out (shorter on very short reels).
- `--fit cover|blur` — `cover` (default) center-crops every asset to 9:16. `blur` keeps non-portrait photos and clips whole and centered over a blurred copy of themselves; portrait assets still use cover.
- `--no-zoom` — skip the slow zoom between 1.0 and 1.12 on photos (clips never zoom); faster renders.
- `--json` — print `report.json` on stdout instead of the summary.

Exit codes: `0` ok, `1` output failed the ffprobe gate, `2` usage or runtime error (missing ffmpeg, empty folder, bad file).

## Output

In `--out` (default `./reel-out`):

- `reel.mp4` — H.264 yuv420p 1080×1920, AAC 48 kHz stereo when music is given, faststart.
- `contact.jpg` — 10 frames from across the reel, 5×2 grid. Open it; the gate cannot see a bad crop.
- `report.json` — gate result, measured duration/resolution/fps, audio info, cut times, `beat_source`, `fit`, `media_used`.

## What's inside

```
SKILL.md                    core method and router
references/film-craft.md    curating, ordering, rhythm, cover vs blur, judging contact.jpg
references/beat-sync.md     how cuts snap to onsets, onsets vs uniform, fitting assets to the track
references/troubleshooting.md  ffmpeg/python/HEIC/VFR/HDR/slow render, exit codes
scripts/reelwright.py       the only entry point
evals/                      fixture photos + 8 s click track, selfcheck.py
docs/                       demo-reel.mp4 and demo-contact.jpg
```

## Troubleshooting

- **`ffmpeg and ffprobe not found on PATH`** — install ffmpeg as above and open a new terminal; the script exits 2.
- **Old ffmpeg (4.x, e.g. Ubuntu 22.04)** — handled automatically via `-vsync cfr`.
- **`python3: command not found`** — use `python` on Windows, or install Python 3.10+.
- **HEIC photos** — not supported: skipped with a warning, exit 2 if they are all you have. Convert first, e.g. `sips -s format jpeg IMG_0001.heic --out IMG_0001.jpg` on macOS.
- **Landscape photos or clips lose their sides** — rerun with `--fit blur`.
- More in [references/troubleshooting.md](references/troubleshooting.md).

## Limits

- `cover` crops non-portrait assets to 9:16 and drops their edges; `blur` keeps them whole over a soft backdrop.
- Clips play at their own speed and loop if shorter than their scene; no trimming, retiming or transitions. No AI video generation, captions or speech.
- Cuts follow a simple energy-onset heuristic (`beat_source: "onsets"`), not a real beat tracker; if it misses, retime assets and rerun, or accept evenly spaced cuts (`beat_source: "uniform"`).
- Audio is loudness-normalised to −14 LUFS. Music rights are yours to sort out.

## Self-check

```bash
python3 evals/selfcheck.py
```

Runs the script on the fixture with music, without music, on a landscape photo with `--fit blur --no-zoom`, and on a mixed photo + video-clip folder; prints `selfcheck ok` on success.
