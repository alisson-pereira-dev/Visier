---
name: craft-sound-design
description: Audio for Visier videos - loudness targets per platform, true peak, dialogue clean-up, music ducking, clean cuts, sound effects, and music licensing. Load when setting the audio of a timeline or reviewing sound.
---

# Sound

Viewers forgive soft pictures more than bad sound. The goal: clear speech at the platform's loudness, music that supports and never competes, no clicks.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: sound. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `SND-MIX-01` | Voice is loudest; SFX are short accents; music supports and ducks under voice. | machine · error | sound-designer |
| `SND-SFX-01` | Place an accent sound where a hero animation lands; keep 3 to 5 SFX per piece. | machine · warn | sound-designer |

<!-- rules:end -->

## Loudness

- Platforms normalize playback. YouTube's reference is -14 LUFS integrated (since 2019); other platforms do not publish a target and -14 LUFS is common practice. Presets use -14 LUFS and -1 dBTP true peak.
- The engine measures and applies loudness in two passes (`loudnorm` with measured values), so the target is reached without pumping.
- Override per video in `timeline.audio.loudness` only with a reason (for example, a broadcast deliverable at -23 LUFS, EBU R128).

## Dialogue

- `audio.highpass` 80 Hz removes rumble (default on).
- `audio.denoise`: `light` for room hum, `strong` for noisy locations (artifacts appear on strong settings: listen to the preview).
- Cuts get a micro-crossfade (`audio.cutCrossfadeMs`, default 12 ms) so they do not click.

## Music

- Put music on a `music` track with `duckUnderSpeech: true`: it dips automatically while the person talks (`audio.duckDb`, default -14 dB).
- Start with `volume` 0.2 to 0.4 for a bed under speech; 0.6 to 0.9 for intros without speech.
- `fadeOut` at the end (0.5 to 1 s, 15 to 30 frames at 30 fps).
- Cut music on a beat or phrase end when possible; avoid starting music on a sentence.

## Effects

Short whooshes on transitions and pops on motion entrances add energy; keep them 6 to 12 dB under speech and do not use one on every cut.

## Licensing (critical)

- Music without a recorded licence triggers a warning before export. Copyrighted music can get the video muted, blocked or demonetized.
- Prefer music the user owns or licensed, CC0, or platform libraries added at upload time.
- Record the licence in `assets/musica/licenses.json`.

## Review checklist

- [ ] Speech intelligible on a phone speaker.
- [ ] No clicks at cuts; no breaths cut in half.
- [ ] Music never masks a word.
- [ ] QA loudness within ±1 LU of the target, true peak under -1 dBTP.

## Sources

- EBU R128 and ITU-R BS.1770 (loudness measurement).
- Production Advice, "YouTube loudness" (productionadvice.co.uk/youtube-loudness): reference -14 LUFS since 2019. Checked 2026-12-01.
- FFmpeg filters documentation: `loudnorm`, `sidechaincompress`, `afftdn`, `highpass`.
