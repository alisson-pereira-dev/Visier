---
name: craft-layout
description: The Visier Layout System - safe areas, platform UI zones, grid, spacing, type scale, contrast, faces, reading time, motion density and colour rules for text and graphics on video. Load before placing any text, caption, lower third, card or picture-in-picture, and when reviewing layout.
---

# Layout of text and graphics on video

Agents pick **slots**; the engine computes pixels (ADR 0009). This skill explains the rules behind the slots so you choose well and can explain a layout to the user. Every number lives in `presets/layout/system.json` and `presets/platforms/*.json` with its source.

<!-- rules:start -->
## Rules you own

<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->

Areas: layout, type, color. `visier rules show <ID>` gives the numbers and the source.

| ID | Rule | Check | Owner |
| --- | --- | --- | --- |
| `TYP-SIZES-01` | At most three type sizes per frame; the main message is the largest. | machine · warn | art-director |
| `TYP-MIN-01` | No on-screen text smaller than the minimum for the format. | machine · error | art-director |
| `LAY-SAFE-01` | All text and logos stay inside the platform safe area. | machine · error | art-director |
| `LAY-AXIS-01` | Every text block in the video shares one axis (same centre line or same left margin). | machine · error | art-director |
| `LAY-FACE-01` | No graphic or caption covers eyes or mouth. | machine · error | art-director |
| `LAY-GROUP-01` | Parts of the same information sit close, share style and move together. | agent · warn | art-director |
| `COL-6030-01` | Graphics follow 60-30-10; the accent marks only emphasis and the CTA. | agent · warn | art-director |
| `COL-CONTRAST-01` | Text contrast against the actual pixels behind it is at least AA; over video always use an outline, shadow or plate. | machine · error | art-director |
| `COL-BRAND-01` | Colors and fonts come from brand.json; no hard-coded colors in templates or presets. | token · error | art-director |

<!-- rules:end -->

## The frame, from outside in

1. **Frame edge.**
2. **Action-safe area:** 3.5% in from each edge. Keep essential action inside.
3. **Graphics-safe area:** 5% in from each edge. All text and graphics inside (EBU R95, ITU-R BT.1848).
4. **Platform UI zones** on vertical video (1080x1920 reference):
   - TikTok: top 240 px, bottom 660 px, 120 px each side, plus the button column (180 px wide, from y = 840) on the right. Measured from TikTok's official safe-zone file.
   - Reels: top ~14%, bottom ~35%, sides ~6% (community guides; Meta publishes no file).
   - Shorts: TikTok values used as a conservative default (no official file found).
5. **Content area** = graphics-safe minus full-width/full-height UI bands. Slots live here.

`visier layout <slot> --platform tiktok --text "..." --json` shows the box, font size, lines and any warning.

## Grid and spacing

- Columns: 6 on 9:16 and 4:5, 8 on 1:1, 12 on 16:9, with small gutters. Slots span columns (`left-2/3`, `right-1/2`, `full`), so elements align across the video.
- One spacing unit = 1.25% of frame height; every margin and gap is a multiple of it.
- Repeat positions: the same kind of element always lands in the same slot within a video. Consistency reads as design.

## Type

| Role | Size (fraction of height) |
| --- | --- |
| display | 0.085 |
| title | 0.06 |
| subtitle | 0.04 |
| caption | 0.034 |
| body | 0.03 |
| minimum | 0.022 |

- At most 2 families and 3 sizes per video. Hierarchy by size and weight, not by many colours.
- Short lines: a lower third title over ~36 characters is a paragraph, not a title. The engine refuses text that does not fit at the smallest allowed size and tells you the character budget.

## Contrast and colour

- Text against its real background needs a contrast ratio of at least 4.5:1 (3:1 for large text), as in WCAG. Video backgrounds change every frame: use outline, shadow or a box from the brand, and check the frames where the background is bright.
- Colour carries meaning: one accent colour for emphasis, the rest neutral. A common heuristic is 60% dominant, 30% secondary, 10% accent (a design convention, not a standard).
- Never rely on red versus green alone (colour blindness).

## Faces

Text never covers a face or mouth. The engine checks face boxes from the ingest and moves to the slot's fallback (`lower-third-left` to `lower-third-right`, and so on) or reports a conflict.

## Time on screen and density

- Text stays at least as long as it takes to read (about 17 characters per second) and at least 5/6 s.
- At most 2 animated elements entering at the same time. One thing at a time is easier to follow.
- No more than 3 flashes per second anywhere (WCAG 2.3.1: risk of seizures).

## Choosing slots

| Element | Slot |
| --- | --- |
| Name and role | `lower-third-left` (or `-right` if the face is on the left) |
| Opening title | `title-center`; `title-top` when the face fills the centre |
| Fact or tip beside the speaker | `callout-left` / `callout-right`, opposite the face |
| Statistic | `title-center` with `counter-number` |
| Captions | `caption-bottom`, or `caption-center` when a lower third is on screen |
| Handle / brand tag | `corner-top-left` / `corner-top-right` |
| Chart, quote card | `fullscreen-card` |
| Closing call to action | `endscreen-main` |
| B-roll keeping the speaker visible | `pip-top-right` / `pip-top-left` |

## Sources

- EBU R95 (2016) Safe areas for 16:9 television production; ITU-R BT.1848-1. Checked 2026-12-01.
- TikTok In-Feed safe zone file, as measured by socialync.io; community Reels guides. Checked 2026-12-01.
- W3C WCAG 2.2: SC 1.4.3 (contrast), SC 2.3.1 (three flashes).
- Josef Müller-Brockmann, *Grid Systems in Graphic Design* (Niggli, 1981): modular grids and consistent placement. Paraphrased.
- Netflix Timed Text Style Guide: reading speed and minimum duration.
