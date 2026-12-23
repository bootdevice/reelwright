# Beat sync

How the script places cuts, what the report tells you, and when to stop fighting it.

## What the script does

With `--music`, the script decodes the track to mono 22.05 kHz 16-bit PCM through ffmpeg (only the first `target` seconds).

1. **RMS energy** per 1024-sample window, hop 512 samples (about 23 ms per step).
2. **Onset strength** = positive jump in RMS from the previous window (a rise counts, a fall is ignored).
3. **Threshold** = `median(flux) + 1.5 × 1.4826 × MAD`, raised to at least `0.008` in normalised RMS so quiet noise does not trigger it.
4. **Peaks:** a window above threshold and at least as high as the previous window and strictly higher than the next one.
5. **Refractory 150 ms:** peaks are taken strongest first; anything within 150 ms of an already kept peak is dropped. That stops one drum hit from becoming three cuts.

Then the script tries to place the cuts:

- With `N` assets there are `N−1` cuts, one per even position `i · T / N`.
- For each position it takes the nearest onset within **0.45 s** that is at least 0.6 s after the previous cut and still leaves 0.6 s for every remaining scene.
- If every position is filled, the result is strictly increasing and `beat_source` is `"onsets"`.
- If any position has no acceptable onset, the whole plan falls back to even splits (`i · T / N`) and `beat_source` is `"uniform"`.

`cuts` in `report.json` are those boundary times in seconds; the sum of scene frames always equals `round(target × fps)`, so rounding never accumulates.

## Reading the report

- `"onsets"` — cuts sit on detected energy jumps, usually within one RMS hop (about 23 ms) of the audible hit. Listen at the cuts when you can; a contact sheet cannot show timing.
- `"uniform"` — even spacing. Either the track has no clear onsets near the split points (pads, ambient, dense mixes, spoken intros) or there are so many assets that the 0.6 s minimum scene pushes the allowed window past the nearest onset.

`beat_source: "uniform"` is not an error. It means do not promise the user "cuts on the beat" for that render.

This detector is a naive energy heuristic, marked in the code with `# ponytail:`. If cuts feel consistently off on real music, the upgrade path is a spectral-flux onset detector or a beat tracker such as librosa (outside this stdlib-only script).

## Fitting assets to the track

- **Assets ≈ length ÷ 2.** For an 8 s track, 4 assets; for 16 s, 7–8; for 30 s, 12–15. That puts scenes at about 2 s. For faster tracks aim for 1.5 s per asset, for slow ones 2.5–3 s.
- **More assets than slots:** remove assets or shorten the reel with `--duration`. Do not expect good beat cuts at 0.7 s per asset.
- **Too few assets for a long track:** cut the track length with `--duration`, or accept long scenes. A four-photo 30 s reel is a slideshow, not a reel.
- **Default length** is the music rounded down, capped at 30 s. `--duration` overrides it; if you ask for more than the song length, the song loops under the reel.
- **Onsets only help near the even positions.** With 4 assets over 8 s the allowed targets are 2, 4 and 6 s ± 0.45 s. A track whose hits sit at 1.3, 3.9 and 5.2 s will fall back to uniform. Reordering assets does not move the target times; changing the count or the duration does. Try `--duration` between the music's natural phrase lengths if you need a different grid.

## When uniform is the right answer

- Ambient, piano, spoken word, or a mix with a loud sustained bed: there is no clear onset to hit.
- You have many short assets and want a steady montage pulse rather than a musical edit.
- The user asked for "evenly paced slideshow" or supplied no music.
- The onsets exist but are sparse and would force one 5-second scene next to three 1-second ones; even rhythm usually reads better.

## Quick checks

- Same fixture, music on: `evals/click-8s.wav` has one click per second; 4 photos over 8 s should give `beat_source: "onsets"` with cuts near 2.0, 4.0 and 6.0 s.
- Music off (`--duration 6`, no `--music`): `beat_source: "uniform"`, cuts at 1.5, 3.0 and 4.5 s, no audio stream.
- Clips follow the same N-asset rule as photos; a clip is just one scene, and it loops if shorter than its scene.
