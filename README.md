# Visier

[![CI](https://github.com/alisson-pereira-dev/Visier/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/alisson-pereira-dev/Visier/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.13-blue)
![Platforms](https://img.shields.io/badge/platforms-Linux%20%7C%20macOS%20%7C%20Windows-lightgrey)

**An open-source video editing team for your coding agent.**

Visier turns Claude Code into a video production crew: a Producer that orchestrates 13 specialised agents (director, art director, scriptwriter, editor, motion designer, caption designer, sound designer, B-roll curator, reviewer and more), backed by researched skills and a local engine built on FFmpeg, faster-whisper and HyperFrames.

Drop raw footage, subtitles or scripts into `workspace/input/`. Get edited, captioned, animated videos in `workspace/output/`. On an ordinary PC, with no cloud and no extra cost.

Portuguese: [README.pt-BR.md](README.pt-BR.md) · Quick start in Portuguese: [docs/pt-BR/guia-rapido.md](docs/pt-BR/guia-rapido.md)

## What it does

- **Cuts spoken video**: silence and filler removal, word-safe cuts, best take from a script, rhythm profiles.
- **Reframes** 16:9 to 9:16 following the speaker's face; punch-ins and Ken Burns moves with keyframes and easing.
- **Captions** from the transcript through the cuts: five presets including karaoke and word highlight; SRT/VTT export.
- **Motion graphics** from 10 templates (lower thirds, titles, callouts, counters, charts, end screens...) rendered by HyperFrames with Anime.js or GSAP, always following your brand kit.
- **Layout by grid**: text goes into named slots; the engine keeps it inside safe areas, away from platform UI and faces, and refuses text that would not fit.
- **Audio**: two-pass loudness to the platform target, music ducking under speech, clean cuts.
- **Estimates before spending**: time, tokens and disk for every job, with green/yellow/red gates. An 8-hour livestream asks first and offers a zero-token local pass.
- **Review with evidence**: automatic QA (loudness, black frames, layout, captions, licences) plus a reviewer agent with a narrative checklist.
- **Visier Studio**: a light local web viewer to watch the edit, the timeline, the transcript with cuts struck through, the team's activity, and to browse videos, assets, templates and outputs.

## Install

Requirements: Python 3.11+, FFmpeg (with libx264, libass, libvpx). Node.js 22+ for motion graphics.

Captions are burned in with FFmpeg's `ass` filter, so the build needs **libass**. `visier doctor` checks it.

| System | FFmpeg with libass |
| --- | --- |
| macOS | `brew install ffmpeg-full`, then put `$(brew --prefix ffmpeg-full)/bin` first on your `PATH` (it is keg-only). The plain `ffmpeg` formula has no libass. |
| Linux | `sudo apt install ffmpeg` (Debian/Ubuntu), or any build with libass |
| Windows | a full build: `winget install Gyan.FFmpeg` (gyan.dev) or BtbN |

```bash
# macOS / Linux
sh install.sh my-channel
# Windows (PowerShell)
.\install.ps1 -Project my-channel
```

Or manually: `pipx install "visier[full]"`, then `visier install` and `visier doctor` inside your project folder.

### Use it in a folder of your own

Visier works in a **separate working folder** that you create for your videos. This repository is only for developing Visier itself: do not run `visier install` inside it (it warns you if you do).

```bash
mkdir my-videos && cd my-videos
visier install        # creates workspace/, the agents and visier.config.json right here
```

Open Claude Code in that folder and put your videos in `workspace/input/`.

Running the installer again is safe. `visier install` checks each step, does only what is missing and never overwrites files you edited in `.claude/`. `visier install --check` reports what is missing without changing anything (exit code 1 if a required step is missing), and `--force` redoes every step.

## Use

Open Claude Code in the project folder:

```
/estimate aula          time, tokens and disk first
/reels aula             full edit for Instagram Reels
/clipes 10 live         ten clips from a long recording
/legendas <job> karaoke change the caption style
/revisar <job>          technical and narrative review
/exportar <job> tiktok  final render
```

Watch it with `visier studio`. Everything also works without an agent: `visier --help`.

## How it works

```
input/ ──► visier estimate ──► gate ──► visier ingest (local, 0 tokens)
       ──► agents decide (direction, script, edit, captions, motion, sound)
       ──► timeline.json (validated) ──► preview ──► reviewer ──► final ──► output/
```

Agents never write FFmpeg commands or pixel coordinates. They write a timeline; the engine renders it with one FFmpeg pass and composites HyperFrames layers with alpha.

## Project layout

| Path | Contents |
| --- | --- |
| `engine/visier/` | Python engine and the `visier` CLI |
| `.claude/agents`, `.claude/commands`, `.claude/skills` | 13 agents, 28 slash commands, 18 skills |
| `templates/` | motion templates (HyperFrames, Anime.js and GSAP) |
| `motion/` | pinned motion runtime |
| `presets/` | platforms, captions, layout, rhythm, fillers |
| `studio/` | Visier Studio front end |
| `schemas/` | `timeline.schema.json` |
| `docs/` | PRD, specs, ADRs, layout system, assets guide, skills survey |
| `tests/` | unit, end-to-end and motion tests (media generated by FFmpeg) |

## Status

Version 0.1.0, MVP. Tested on Linux with FFmpeg 6.1, Python 3.13 and Node 22. See `docs/REPORT-0.1.md` for what was verified and what was not.

## Licence

MIT. Third-party tools keep their own licences: FFmpeg is installed from your system package manager, not bundled; GSAP is free but not open source and is optional (Anime.js, MIT, is the default); HyperFrames is Apache 2.0.
