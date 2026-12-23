# Film craft

The script gives you a clean cut. This file is about the decisions it cannot make for you.

## Curate before you encode

Open the folder and look at every asset before running anything. Drop duplicates, burst leftovers, blurry shots, screenshots, anything with someone mid-blink. Ten strong assets beat thirty random ones; a 15-second reel with eight good photos is a finished piece, a 30-second reel with twenty filler photos is a chore to watch.

For clips, watch or sample each one: check who or what is in the first second (that is what the scene shows), whether it is steady, and whether it already has motion. A clip that pans hard plus a beat cut every 2 seconds can feel frantic; give it a longer scene if the track allows.

Convert HEIC stills to JPEG before they go in the folder — the script skips them with a warning.

## Order is the edit

Rename or copy the keepers into a clean folder; filename order is the running order. There is no `--order` flag on purpose. A reliable shape for 15–30 seconds:

- **Open (first 1–2 assets):** the single strongest image or clip, something that reads in half a second. Vertical, sharp, a face or a clear subject.
- **Middle (the bulk):** vary the energy. Alternate wide and close, person and place, still and motion. Do not put two near-identical shots side by side. Put clips where the track lifts.
- **Close (last 1–2 assets):** the payoff: the best smile, the widest view, a calm photo that lets the fade-out land. Never end on a weak or busy frame.

## Rhythm

- 1.5–2.5 s per still is the comfortable range; 1.5–3 s per ordinary clip. Under 1 s only for a fast montage on a fast track; the script refuses scenes shorter than 0.6 s.
- More assets than the music comfortably holds? Cut assets, do not shrink every scene to half a second.
- Fast track → shorter scenes, more cuts, prefer clips and high-contrast photos. Slow track → longer scenes, calm portraits, fewer clips.
- The fade-out takes 0.5 s of music at the end; make sure the last asset is one you are happy to see fade.

## Cover or blur

- `--fit cover` (default) fills the frame edge to edge and center-crops. Right for portrait photos and portrait clips, and for landscapes where the subject sits in the middle third.
- `--fit blur` shows a non-portrait asset whole and centered over a blurred copy of itself. Use it when the sides matter: groups, buildings, landscapes, wide clips, screenshots of something, anything where cover would cut people or text in half. Portrait assets in the same folder still use cover, so mixing costs nothing.
- `blur` reads softer and more "slideshow"; `cover` reads more cinematic. Do not mix the two in one run — pick for the folder, not per asset.

## What to look for in contact.jpg

Open the image; ten thumbnails in a 5×2 grid, evenly spaced across the reel. Check every cell:

- **Black, white or flat frames** — a broken asset, a clip that starts dark, or a photo that failed to decode. Remove or replace it.
- **Stretched or squashed people** — usually a bad source or an odd aspect ratio; look at the original.
- **The wrong asset or wrong position** — rename and rerun.
- **Chopped heads or missing edges** — switch to `--fit blur` or swap the photo for a more vertical one.
- **Blur seams that look like a mistake** — a landscape asset where the sharp photo is too small inside the frame; try cover instead.
- **No visible change between cells where a cut should be** — the scene may be too long, or two adjacent assets look the same.
- **Clips that never seem to move** — the scene may be showing only the first, static part; check the clip.

`report.json` tells you the measured facts (duration, resolution, fps, audio, `cuts`, `beat_source`, `media_used`). It cannot see any of the list above.

## Common mistakes

- Reporting the file from exit code 0 without opening the contact sheet.
- Running on the raw camera folder instead of a curated copy.
- Using `--duration` far beyond what the material supports, then padding with repeats.
- Putting the best asset first and letting the reel end on the weakest one.
- Choosing `cover` for a set of group photos and cropping half the people out.
- Letting a clip with its own soundtrack in: clip audio is dropped, so plan for the music track to cover it.

## Before reporting

Say what the reel is: length, assets in order, cut times and whether they came from `onsets` or `uniform`, and the paths to `reel.mp4`, `contact.jpg` and `report.json`. If anything looked off in the contact sheet and you could not fix it, say so plainly instead of hiding it.
