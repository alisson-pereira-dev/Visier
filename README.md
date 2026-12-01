# Visier

**An open-source video editing team for your coding agent.**

Visier turns Claude Code into a video production crew: a producer that orchestrates specialized agents (director, scriptwriter, editor, motion designer, art director, reviewer and more), backed by deeply researched skills and an optimized local engine built on FFmpeg, faster-whisper and HyperFrames.

Drop raw footage, subtitles or scripts into `workspace/input/`. Get edited, captioned, animated videos in `workspace/output/`. On an ordinary PC.

> Status: planning. See [docs/PRD.md](docs/PRD.md). Portuguese: [README.pt-BR.md](README.pt-BR.md).

## Principles

- **Agents plan, the engine executes.** Every edit is a validated `timeline.json`, never raw FFmpeg written by an LLM.
- **Estimate before you spend.** Time, tokens and disk are shown before any large job. An 8-hour livestream asks for confirmation.
- **The LLM never watches the video.** It reads compact transcripts and contact sheets; heavy work runs locally for free.
- **Layout by grid, not by guess.** Text goes into named layout slots; the engine computes safe, readable positions.
- **Everything is reviewed.** A reviewer agent checks technical and narrative quality with evidence.
- **Truly open core.** MIT, with permissive dependencies only. Proprietary-licensed libraries stay optional.

## License

MIT. Third-party tools keep their own licenses. FFmpeg is installed from your system package manager, not bundled.
