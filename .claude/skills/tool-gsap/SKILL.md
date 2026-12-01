---
name: tool-gsap
description: GSAP for Visier motion templates - the video-specific rules (paused, seekable, registered timelines), easing vocabulary and when to choose GSAP over Anime.js. Load when writing or editing anim.gsap.js in a Visier template. General GSAP API questions go to the official gsap-core and gsap-timeline skills.
---

# GSAP in Visier templates

`visier install` adds the official GreenSock skills (`greensock/gsap-skills`, MIT): `gsap-core`, `gsap-timeline`, `gsap-performance`. Use them for the API. This skill covers only what changes when GSAP drives a video frame by frame.

Licence: GSAP is free for commercial use under the "Standard No Charge" licence (Webflow), but it is not open source. Visier installs it from npm and never copies its code. Every template also ships an Anime.js version (ADR 0005).

## The template pattern

```js
var X = visierApply();                       // applies params, brand and layout box
var tl = gsap.timeline({paused: true});
tl.fromTo("#title", {y: 40, opacity: 0}, {y: 0, opacity: 1, duration: 0.5, ease: "power3.out"}, 0.15);
tl.to("#title", {opacity: 0, duration: 0.35, ease: "power2.in"}, X.outAt(0.4));
tl.set({}, {}, X.d);                         // pad the timeline to the clip duration
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;             // literal key: the linter checks it
```

## Rules

- `paused: true`, absolute positions in seconds (third argument). HyperFrames seeks; it never plays.
- `fromTo` for every entrance: the start state must be part of the tween.
- Transform properties (`x`, `y`, `scale`, `rotation`, `opacity`), not `left`/`top`/`width`.
- Finite repeats only.
- End on an empty or settled frame: start the exit at `X.outAt(len)`.
- Spans need `display: inline-block` to transform (`visierSplitWords` already does it).

## Easing vocabulary

| Feeling | GSAP ease |
| --- | --- |
| Confident entrance | `power3.out` |
| Soft entrance | `power2.out` |
| Exit | `power2.in` |
| Playful pop | `back.out(1.6)` |
| Mechanical | `none` |
| Smooth both ends | `power2.inOut` |

Keep one family per video (the brand's easing in `brand.json`).

## Choose GSAP when

- Text animates per letter or word with complex staggers, or SVG shapes morph.
- The timeline nests or has many labels.
Otherwise prefer Anime.js: it is MIT and rendered faster on CPU-only machines in our tests.

## Sources

- greensock/gsap-skills, commit aed9cfd (MIT): gsap-core, gsap-timeline. Checked 2026-12-01.
- GSAP Standard No Charge licence: https://gsap.com/community/standard-license/
- HyperFrames runtime notes on GSAP (`references/runtimes.md`, Apache 2.0).
