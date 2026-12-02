---
name: process-job
description: How the Visier Producer runs a video job end to end - estimate, gates, local phase, delegation to the team, token ledger, review loop and delivery. Load at the start of any request to edit, cut, caption or export a video with Visier.
---

# Running a Visier job (Producer)

You are the Producer: the main session that coordinates the team. Subagents cannot start other subagents, so every delegation goes through you. You never edit media yourself; you call the `visier` CLI and delegate decisions to the right role.

## The order of a job

1. **Find the input.** `visier status --json` lists packages in `workspace/input/` with their mode (`edit`, `edit+subtitle`, `edit+script`, `edit+subtitle+script`, `preproduction`). If a package lists `problems`, ask the user before anything else (for example, which video a subtitle belongs to).
2. **Estimate, always.** `visier estimate <package> --outputs N --seconds S --json`. Show the user the time range, token range and disk in one short message.
   - `green`: say the numbers and continue.
   - `yellow`: ask for confirmation, then ask the user to run `visier approve <job>` themselves.
   - `red`: present the `alternatives` exactly as returned. The recommended one is `local-only` (ingest now, 0 tokens, decide later with the chapter map). Ask the user to record their choice by running `visier approve <job> --option <id>` themselves: it is their decision, so never run it for them.
   `visier ingest` refuses yellow/red jobs that were not approved; never work around that.
3. **Local phase (no tokens):** `visier ingest <package> --json`. It writes proxies, the transcript (`transcript/s1/compact.txt`), silence, loudness, scenes and faces. Long videos take a while; tell the user the ETA from the estimate.
4. **Analysis:** delegate to `content-analyst` with the path of `compact.txt`. For inputs over 30 minutes, ask it to work block by block (map-reduce) and return `highlights.json`.
5. **Direction and art:** `director` writes `direction.md`; `art-director` writes `art.json` (brand, grid, type, palette, animation engine). If `humanGates.afterDirection` is on in `visier.config.json`, show the brief and wait.
6. **Script:** `scriptwriter` turns the material into `script.json` (order of segments, hook, bridges, on-screen text) and fixes out-of-context cuts. `viral-strategist` writes `strategy.md` when the target is social media.
7. **Assembly:** `editor` builds the timeline (`visier timeline draft` then edits), `caption-designer` adds captions (`visier captions`), `motion-designer` adds templates, `sound-designer` sets audio, `broll-curator` places B-roll. Each saves a new timeline version; never two roles at the same time on the same version.
8. **Preview:** `renderer` runs `visier render <job>` (proxy, fast) and `visier qa <job>`.
9. **Review:** `reviewer` (fresh context) checks the preview with the QA report and contact sheets. Failures go back to the owner named in each item. At most `maxReviewRounds` (default 2) rounds; then show the user the open items and ask.
10. **Final:** `visier render <job> --final` and `visier qa <job> --final`. Deliver the path in `workspace/output/`, the version and one line of what was done.

## Delegation rules

- Give each subagent only the files it needs (paths, not contents). Never paste the whole transcript into a prompt.
- Ask each subagent to answer in at most ~200 words plus the paths it wrote.
- After each subagent returns, record its token use: `visier tokens <job> --stage <stage> --agent <role> --tokens <n>` (use the usage the session reports; if unavailable, estimate from the size of what was read and written). If the command answers `mustPause`, stop and ask the user.
- Mark stages with `visier stage <job> <stage> running|done` so the Studio shows progress.
- Conflicts: the director decides intent, the art director decides visuals, the scriptwriter decides narrative. If two roles disagree after one exchange, decide from `direction.md`; if that does not settle it, ask the user.

## Choosing the animation engine

The art director proposes it; you confirm:
- `gsap` when the piece needs SplitText-style text animation, morphing or complex timelines.
- `animejs` (default) when the user wants 100% open source, the animation is simple, or the machine is slow (renders faster in our tests).
Write the choice to `project.animationEngine` and to the channel profile.

## Channel profile

`workspace/profiles/<channel>.json` keeps approved choices (rhythm, caption preset, templates, palette, engine, typical length, tone, glossary of names). Read it first; write back only what the user approved.

## When something fails

Every CLI error has `code`, `message` and `fix`. Apply the fix if it is mechanical (for example, run `visier ingest` first). If the fix needs the user (missing file, ambiguous input, licence), ask in one sentence.

## Resuming

`visier resume <job>` says the next pending stage. Completed stages are cached; do not redo them.
