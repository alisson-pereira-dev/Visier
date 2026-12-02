---
name: craft-motion-design
description: Motion design for Visier - choosing and parametrizing templates, timing and easing based on the principles of animation, density limits, brand consistency, and how to create a new template. Load when adding motion graphics to a timeline or designing a template.
---

# Motion design

Motion graphics exist to make the message clearer: who is speaking, the number that matters, the list being said. If an animation does not help understanding, cut it.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: motion. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `MOT-EASE-01` | Entrances decelerate, exits accelerate; never animate text with linear easing. | token · error | motion-designer |
| `MOT-DUR-01` | Use only the kit's duration tokens. | token · error | motion-designer |
| `MOT-ANTIC-01` | Large elements (title, counter, end screen) prepare before the main move. | agent · warn | motion-designer |
| `MOT-STAGGER-01` | Elements of the same group enter in reading order with a small offset. | machine · warn | motion-designer |
| `MOT-HERO-01` | At most one hero motion on screen at a time; everything else is quiet. | agent · warn | art-director |

<!-- rules:end -->

## Use a template first

```
visier template list
visier template preview lower-third-slide --platform reels --engine animejs
```

| Need | Template | Slot |
| --- | --- | --- |
| Who is speaking | `lower-third-slide` | `lower-third-left/right` |
| Opening or chapter title | `title-reveal` | `title-center`, `title-top` |
| Tip or fact | `callout-box` | `callout-left/right` |
| Statistic | `counter-number` | `title-center`, `callout-*` |
| Comparison | `bar-chart` | `fullscreen-card` |
| Emphasis accent | `shape-burst` | `title-center`, `callout-*` |
| Hide a cut | `transition-wipe` | `fullscreen-card` |
| Creator tag | `handle-tag` | `corner-top-*` |
| Memorable line | `quote-card` | `fullscreen-card`, `title-center` |
| Call to action | `end-screen` | `endscreen-main` |

Add it as a motion clip:

```json
{"id": "lt1", "template": "lower-third-slide", "at": 45, "duration": 120,
 "slot": "lower-third-left", "params": {"title": "Maria Souza", "subtitle": "Editora"}}
```

Colours default to the brand (`brand.primary`, `brand.secondary`); the template takes position and size from the layout engine.

## Timing

- Entrances 0.3 to 0.6 s, exits 0.25 to 0.4 s (Visier defaults). Exits are faster than entrances.
- Hold long enough to read (see `craft-layout`): a two-line lower third needs about 3 s on screen.
- Enter on the word, not before it: place `at` at the first word of the name or number.
- Leave empty space around cuts: avoid starting a motion clip in the 4 frames around a cut.

## The principles that matter on screen

From the twelve principles of animation (Thomas and Johnston), these carry over directly:

- **Slow in and slow out:** nothing starts or stops instantly; use ease-out to enter, ease-in to leave.
- **Anticipation:** a small preparatory move (a bar growing before the text) tells the eye where to look.
- **Staging:** one idea at a time, in a clear place.
- **Follow-through and overlapping action:** stagger related parts (title, then subtitle 0.1 to 0.15 s later).
- **Timing:** speed is meaning; fast feels energetic, slow feels calm. Match the rhythm profile.
- **Exaggeration, carefully:** overshoot (`back.out`, `outBack`) for playful brands only.
- **Appeal and consistency:** one easing family and one entrance style per video.

## Density

- At most 2 elements entering at once, and roughly one motion element per 10 to 15 s of talking head unless the brief asks for more.
- No motion under captions; lower thirds and captions must not overlap (use `caption-center` when a lower third is up).

## Making a new template

1. `visier template new my-template` (copies `callout-box`).
2. Edit `index.html` (markup and CSS using `var(--x)`, `var(--y)`, `var(--w)`, `var(--h)`, `var(--font-px)`, `var(--c-*)`, `var(--p-<param>)`), `anim.animejs.js` and `anim.gsap.js`.
3. Declare params with types and `maxChars` in `template.json`; list the params that drive layout in `layoutText`.
4. `visier template validate my-template`, then `visier template preview my-template` in 9:16 and 16:9.
5. Rules: no hard-coded colours or pixel positions, no randomness or clocks, exit before the end.

## Sources

- Frank Thomas and Ollie Johnston, *The Illusion of Life: Disney Animation* (Abbeville, 1981): the twelve principles. Paraphrased.
- Richard Williams, *The Animator's Survival Kit* (Faber, 2001): timing and spacing.
- HyperFrames composition contract (see `tool-hyperframes`).
