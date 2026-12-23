---
name: reelwright
description: Builds a local vertical 1080x1920 MP4 reel from a folder of photos and short video clips plus one music track, snapping cuts to the beat, with a contact sheet and a measured ffprobe report. Use whenever the user wants a vertical video, reel, short, TikTok/Shorts/Reels clip, a slideshow from photos or short clips with music, photo-to-video, or says "собери ролик из фото под музыку", "собери ролик из клипов под музыку", "сделай вертикальный ролик", "make me a reel". Runs fully offline with Python and ffmpeg, no API keys, no cloud. Not for editing long videos, AI video generation, captions or subtitles, speech, or music licensing.
license: MIT
compatibility: Requires Python 3.10+, ffmpeg and ffprobe on PATH.
---

# reelwright

I turn a folder of photos and short clips plus a song into a real vertical 1080×1920 MP4 on this machine. One script, ffmpeg, no accounts, no uploads. The script proves the file is technically valid; I prove it looks right.

## What I need

- Python 3.10+ and `ffmpeg`/`ffprobe` on `PATH`. If either is missing the script exits 2 and prints how to install it. Old 4.x builds work (`-vsync cfr` fallback).
- A folder of assets: photos `.jpg/.jpeg/.png/.webp` and short clips `.mp4/.mov/.webm/.m4v`, sorted together by filename, one scene per asset. Clip audio is ignored. HEIC/HEIF is skipped — convert to JPEG/PNG first.
- Usually one music file. With music the length defaults to the song rounded down, capped at 30 s; without music 15 s.
- Commands below say `python3`; on Windows that is `python` (or `py`).

## Quick start

```bash
python3 scripts/reelwright.py --media evals/photos --music evals/click-8s.wav --out reel-out
python3 scripts/reelwright.py --media my-photos-and-clips --duration 12 --fit blur --out reel-out
```

Flags: `--out DIR` (default `./reel-out`), `--duration SEC`, `--fps 30`, `--crf 20`, `--fit cover|blur` (default `cover`; `blur` shows non-portrait photos and clips whole over a blurred fill), `--no-zoom` (faster; clips never zoom), `--json`. Exit codes: 0 ok, 1 gate failed, 2 bad input or missing tool.

## The loop I never skip

1. **Run** the script and read the summary or the JSON.
2. **Open `contact.jpg`** and look at all ten cells with a person's eye: black or blank frames, stretched faces, wrong asset or order, chopped heads, hard blur seams, cuts that feel late or early.
3. **Fix the cause and rerun**: rename assets, convert HEIC, switch to `--fit blur`, change `--duration`, reorder so stronger assets land on the beats.
4. **Only then report**: the `reel.mp4` path, measured length and resolution, cut times, `beat_source`, and mention `contact.jpg` and `report.json`.

Exit 0 means the file passed the ffprobe gate: H.264 `yuv420p` 1080×1920 at the requested fps, duration within ±0.25 s of target, AAC 48 kHz stereo matching the video within 0.1 s when music is given (and no audio when it is not), non-empty contact sheet. It does **not** mean the video looks good. I never call a reel done without looking at the frames; if I could not open the contact sheet, I say it is not visually verified.

## References

Read only what the job needs:

- `references/film-craft.md` — read when choosing and ordering assets, setting scene rhythm, picking `cover` vs `blur`, or judging the contact sheet.
- `references/beat-sync.md` — read when cuts ignore the beat, `beat_source` is `uniform`, or deciding how many assets fit the track.
- `references/troubleshooting.md` — read when the script exits 1 or 2, ffmpeg is old or missing, HEIC shows up, clips are VFR/HDR, or rendering is slow.

## Limits

- Photos and short clips only. Clips play at their own speed and loop to fill their scene; no trimming, retiming, speed ramps or transitions beyond the cut. Not a long-video editor, no AI video generation, no captions, subtitles or speech.
- `cover` crops non-portrait assets to 9:16; `blur` keeps them whole over a soft backdrop.
- Beat detection is an energy heuristic, not a trained beat tracker. Music rights are the user's responsibility.
- Demo: `docs/demo-reel.mp4` and `docs/demo-contact.jpg`. After changing the script, `python3 evals/selfcheck.py` must print `selfcheck ok`.
