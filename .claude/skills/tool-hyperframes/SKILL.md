---
name: tool-hyperframes
description: HyperFrames (HTML to video) as used by Visier - the composition contract, how Visier templates are filled and rendered to transparent WebM, determinism rules, performance and troubleshooting. Load when creating or debugging a motion template or a motion render.
---

# HyperFrames in Visier

HyperFrames (Apache 2.0, by HeyGen) renders an HTML page with seekable animations into video: it seeks each frame in headless Chrome and encodes with FFmpeg, so the same input gives the same output. Visier pins the npm version in `motion/package.json` (currently 0.10.4) and renders only motion layers with it (ADR 0002).

## How Visier uses it

1. A template folder has `template.json`, `index.html`, `anim.animejs.js`, `anim.gsap.js`.
2. The engine resolves the layout slot to a pixel box, merges params with the brand kit, and writes a composition: `index.html` with `window.VISIER` (params, box, font size, colours) and the animation file for the chosen engine.
3. It runs `hyperframes render --format webm` (VP9 with alpha), cached by a hash of the composition, and the final FFmpeg pass overlays it.

Telemetry is always off: the engine sets `HYPERFRAMES_NO_TELEMETRY=1` and `DO_NOT_TRACK=1`, and never runs `hyperframes events` or account commands (ADR 0012).

## The composition contract (what must be true)

- The root has `data-composition-id="main"`, `data-start="0"`, `data-width`, `data-height` and `data-duration`. The root duration is the render length.
- Timed elements carry `class="clip"`, `data-start` and `data-duration` in seconds.
- Animations are a function of time only: no `Date.now()`, no unseeded `Math.random()`, no timers, no network, no `repeat: -1`.
- GSAP: one paused timeline, registered last with `window.__timelines["main"] = tl`. The linter checks this statically, so write it literally in the file.
- Anime.js v4: `autoplay: false`, and push every instance to `window.__hfAnime`.
- Set start states inside the tween (`fromTo`, or `[from, to]` arrays in Anime.js), not in CSS.
- Do not tween `display` or `visibility` on a `.clip`; animate a child.
- Fonts: only bundled ones resolve by name; others need `@font-face` to a local file.
- `data-track-index` is only an editor lane; paint order is CSS `z-index`.

`visier template validate <id>` checks the Visier-specific rules (registration, no hard-coded colours or pixel positions, deterministic code). `npx hyperframes lint` inside a composition folder checks the HyperFrames rules.

## Performance

- Render cost grows with frames x resolution. A 2 s lower third at 1080x1920 took about 12 s (Anime.js) and about 45 s (GSAP) on a 2-core CPU without GPU in our tests. Keep motion clips short and let the FFmpeg pass carry the footage.
- Without a GPU, Chrome's GPU probe stalled the first capture session in our tests. The engine passes `--no-browser-gpu` unless `visier doctor` found a GPU, and `--protocol-timeout 30000` so a stall retries after 30 s instead of 5 min.
- Rendered layers are cached; changing a word re-renders only that clip.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| Blank layer | timeline not registered, or registered before an async build; register last |
| `gsap_timeline_not_registered` lint error | write `window.__timelines["main"] = tl;` literally |
| Render stuck at frame 0 | GPU probe stall: confirm `--no-browser-gpu`; check nothing else is using the CPU |
| Text cut at the edge | the text exceeds the template's `maxChars`, or the slot is too small for the format |
| Wrong colours | a colour was hard-coded; use `var(--c-*)` or a `color` param |

## Sources

- heygen-com/hyperframes, commit 12afa42: `docs/reference/html-schema.mdx`, `skills/hyperframes/SKILL.md` (contract section), `references/runtimes.md`, `packages/core/src/runtime/adapters/animejs.ts`, CLI help (Apache 2.0). Checked 2026-12-01.
- Visier measurements in this repository (`tests/test_motion.py`).
