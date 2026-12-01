---
name: process-timeline
description: The timeline.json contract of Visier - structure, frame-based time, tracks, clips, camera keyframes, slots, captions, motion and audio - and how to edit it safely with the visier CLI. Load before reading or writing any Visier timeline.
---

# Writing Visier timelines

Every edit in Visier is a `timeline.json` validated by `schemas/timeline.schema.json`. You never write FFmpeg commands and never write pixel coordinates. The engine renders exactly what the timeline says.

## Time

- One frame rate per timeline: `project.fps`, written as a fraction (`"30/1"`, `"30000/1001"`). Never `29.97`.
- Every time value is an integer number of frames at that rate. 1 s at 30/1 = 30 frames.
- Clip source range: `in` (first frame used) and `out` (frame after the last, exclusive). Length = `out - in`.
- `at` is where the clip starts on the timeline. The main video track must start at 0 and have no gaps or overlaps.
- Transcripts are in seconds. Convert with `frames = round(seconds * fps)`; for cut points prefer the CLI (`visier timeline draft --keep s0004..s0009`) which converts and snaps to word boundaries for you.

## Tracks (separate and typed)

| kind | purpose | key fields |
| --- | --- | --- |
| `video` | main footage (exactly one) | clips with `in`, `out`, `at`, `reframe`, `camera`, `transitionIn`, `transcript` |
| `broll` | cutaways, picture-in-picture | same as video; optional `slot` for PiP |
| `motion` | HyperFrames templates | `template`, `params`, `at`, `duration`, `slot` |
| `caption` | captions (one track) | `preset`, `slot`, `highlight`, `blocks` |
| `music`, `sfx`, `voice` | audio | clips with `volume`, `fadeIn`, `fadeOut`; `duckUnderSpeech` on the track |

`z` orders visual tracks (main 0, B-roll 10, motion 20, captions 50 are good defaults).

## Workflow with the CLI

```
visier timeline draft <job> --rhythm padrao            # speech-based cut, fillers removed, word-safe
visier timeline draft <job> --keep s0003..s0011,s0015  # keep only these segments
visier timeline draft <job> --best-take                # with a script: keep the last complete take
visier timeline show <job> --json                      # read the latest version
visier timeline save <job> --file edited.json          # validate and store as a new version
visier timeline validate <job|file>                    # errors carry path + fix
visier timeline diff <job> --a 2 --b 3
visier captions <job> --preset karaoke --slot caption-bottom
```

To edit: read the latest version, change only your part, save as a new version. Never edit an old version in place; the Studio and the reviewer compare versions.

## Reframing and camera

- `reframe.mode`: `face` (tracks the largest face, smoothed), `center`, `fixed` (with `x`, `y` in 0..1), `fit` (letterbox, no crop).
- `camera`: keyframes `{at, zoom, x, y, ease}` with `at` relative to the clip start. `zoom` 1.0 to 3.0. `ease`: `linear`, `ease-in`, `ease-out`, `ease-in-out`, `hold` (instant jump: a punch-in), `cubic-bezier(...)` (approximated by ease-in-out in the MVP).
- Digital zoom above ~1.3x on 1080p sources softens the picture; on 4K sources up to 2x is fine.

## Layout

Text and graphics never carry coordinates. Use a slot: `title-center`, `title-top`, `lower-third-left`, `lower-third-right`, `caption-bottom`, `caption-center`, `callout-left`, `callout-right`, `corner-top-left`, `corner-top-right`, `pip-top-left`, `pip-top-right`, `fullscreen-card`, `endscreen-main`. Check one with `visier layout <slot> --platform reels --text "..."`. Details: `craft-layout`.

## Provenance

Add `provenance: {createdBy: "<role>", reason: "<why, max 280 chars>"}` to what you create. The reviewer reads it.

## Common validation errors

| Message | Fix |
| --- | --- |
| Gap of N frames | `visier timeline pack <job>` or move clips |
| Clip ends at frame X but the source has Y | use an `out` within the source |
| Template does not support slot | use a slot listed by `visier template list` |
| '<param>' has N characters | shorten the text; the template would overflow |
| Caption line over the preset limit | rebuild with `visier captions` |
