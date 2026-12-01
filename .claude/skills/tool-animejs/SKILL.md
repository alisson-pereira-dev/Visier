---
name: tool-animejs
description: Anime.js v4 for Visier motion templates - the API Visier uses (createTimeline, add, stagger, eases), the HyperFrames registration rule, milliseconds versus seconds, and GSAP equivalents. Load when writing or editing anim.animejs.js in a Visier template.
---

# Anime.js v4 in Visier templates

Anime.js (MIT, Julian Garnier) is Visier's default animation engine: fully open source and fast to render. Visier pins `animejs@4.5.0` because HyperFrames' adapter targets the v4 `seek(ms)` API (npm already has 5.0.0; upgrade only after testing the adapter).

## The template pattern

```js
var X = visierApply();
var tl = anime.createTimeline({autoplay: false});
tl.add("#title", {y: [40, 0], opacity: [0, 1], duration: 500, ease: "outCubic"}, 150);
tl.add("#title", {opacity: [1, 0], duration: 350, ease: "inQuad"}, X.outAt(0.4) * 1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);                    // unregistered instances are never seeked
```

## Rules

- **Milliseconds.** Durations and positions are in ms. `X.d` and `X.outAt()` are seconds: multiply by 1000.
- `autoplay: false` on every timeline or animation.
- From-to arrays (`opacity: [0, 1]`) so each seek computes the state from time alone.
- v4 global: `anime.createTimeline`, `anime.animate`, `anime.stagger`. The v3 call `anime({targets})` does not exist.
- `tl.add(targets, params, position)`: position in ms from the timeline start.
- Plain objects animate too (counters): `tl.add(obj, {v: [0, 100], onUpdate: () => el.textContent = ...}, 0)`.

## Eases (v4 names) and GSAP equivalents

| Anime.js | GSAP |
| --- | --- |
| `outCubic` | `power2.out` |
| `outQuart` | `power3.out` |
| `inQuad` | `power1.in` |
| `inOutQuad` | `power1.inOut` |
| `outBack(1.6)` | `back.out(1.6)` |
| `linear` | `none` |

## Staggers

`delay: anime.stagger(80)` staggers by 80 ms; `anime.stagger(80, {from: "center"})` from the middle.

## Sources

- Anime.js v4 documentation: https://animejs.com/documentation (checked 2026-12-01)
- juliangarnier/anime README and v3 to v4 migration guide (MIT).
- HyperFrames Anime.js adapter, `packages/core/src/runtime/adapters/animejs.ts` (Apache 2.0), commit 12afa42.
