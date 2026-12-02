---
name: craft-editing
description: The craft of cutting spoken video in Visier - why and where to cut (Murch's priorities), rhythm profiles, jump cuts, punch-ins and Ken Burns moves, B-roll timing, J and L cuts, and how to express each decision in the timeline. Load when building or revising the edit of a talking head, podcast, class or livestream.
---

# Editing spoken video

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: editing. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `EDT-MURCH-01` | Justify each cut by emotion, then story, then rhythm, then eye-trace, in that order. | agent · warn | editor |
| `EDT-PACE-01` | In short-form, change something on screen every few seconds; nothing static too long. | machine · warn | editor |
| `EDT-JUMP-01` | A jump cut on a static talking head changes framing (punch-in or punch-out). | machine · error | editor |
| `EDT-SPLIT-01` | When continuous speech crosses a shot change, prefer a J or L cut to a hard cut. | agent · warn | editor |
| `EDT-WORD-01` | Never cut inside a word; cut points snap to silence on the waveform. | machine · error | editor |

<!-- rules:end -->

## What a cut must serve, in order

Walter Murch ranks the reasons for a cut and says to sacrifice the lower ones before the higher ones: emotion first, then story, then rhythm, then eye-trace, then the two-dimensional screen plane, then three-dimensional continuity. For spoken video this means: keep the moment that carries the feeling and the argument, even if the cut point is imperfect; never keep a "clean" cut that loses the point.

## Rhythm profiles (`presets/profiles/rhythm.json`)

| Profile | Pause kept | Padding | Use for |
| --- | --- | --- | --- |
| `calmo` | pauses under 0.7 s | 0.20 s before, 0.30 s after | interviews, emotional stories, teaching hard ideas |
| `padrao` | under 0.45 s | 0.12 / 0.18 s | most talking heads |
| `rapido` | under 0.30 s | 0.06 / 0.10 s | short-form hooks, energetic creators (about one cut every 1.3 to 1.5 s, as in the Tella calibration) |

Start with `visier timeline draft <job> --rhythm <profile>`; it cuts on detected silence, removes fillers and repetitions, and snaps every cut to word boundaries. Then make editorial decisions on top.

## Where to cut

- **On the thought, not the breath.** Cut where a new idea starts. Keep a short breath before a punchline: comedic and dramatic pauses are content.
- **Never mid-word.** The engine snaps, but check `firstWord`/`lastWord` of each clip when you hand-edit ranges.
- **Remove false starts and restarts** ("então o, o que eu queria dizer"): keep the complete restatement.
- **Laughs and reactions stay** unless they run long.
- **Keep the last complete take** of a repeated line (`--best-take` with a script).

## Hiding jump cuts

A jump cut inside one static shot is accepted on social video, but alternate how you mask it:

| Move | How in the timeline | When |
| --- | --- | --- |
| Punch-in | `camera: [{at:0, zoom:1.0}, {at:k, zoom:1.18, ease:"hold"}]` | an emphasised word; hold until the next cut |
| Ratchet | several `hold` keys stepping 1.12, 1.20, 1.28 | a list of items said in sequence |
| Ken Burns push | two keys, zoom 1.0 to 1.10-1.14, `ease-in-out` across the line | an insight or thesis line; the only smooth move |
| B-roll | clip on a `broll` track over the cut | when there is footage of what is said |
| Motion card | a template over the cut | a number, name or list worth seeing |

Do not zoom every cut: alternate between no zoom, punch-in and B-roll so the rhythm does not become a pattern the viewer notices. Peak zoom above 1.3 on 1080p sources looks soft.

## B-roll timing

- Enter on the word that names the thing, or slightly before it; leave at the end of the phrase.
- Minimum about 1.5 s on screen, so it reads; more than ~5 s without returning to the speaker loses the human connection.
- Picture-in-picture (`slot: pip-top-right`) when the speaker's face carries the emotion.

## J and L cuts

Let the next speaker's audio start before their picture (J) or the previous audio continue under the next picture (L) for conversation and podcasts. In the MVP the main track cuts sound and picture together; use a `voice` audio clip to lead or extend audio across a cut.

## Long recordings and lives

Work from `highlights.json`: pick self-contained moments of 20 to 90 s, each with its own hook. Check context with the scriptwriter before rendering (a clip that starts with "and then" needs a bridge).

## Sources

- Walter Murch, *In the Blink of an Eye* (2nd ed., Silman-James, 2001): the rule of six. Paraphrased.
- Roy Thompson and Christopher J. Bowen, *Grammar of the Edit* (4th ed., Routledge, 2017): motivation, J/L cuts, jump cuts.
- Ken Dancyger, *The Technique of Film and Video Editing* (6th ed., Routledge, 2018): pace and rhythm.
- louisedesadeleer/add-zooms and cut-video (Tella, MIT): punch, ratchet and Ken Burns vocabulary; aggressive rhythm calibration. Commits 34db910 and a5a87a6.
