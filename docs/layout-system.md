# Visier Layout System

The reference behind spec 009 and the `craft-layout` skill. Agents choose slots; the engine (`engine/visier/layout.py`) computes boxes; QA and the timeline validator enforce the rules below. Every number is stored in `presets/layout/system.json`, `presets/layout/slots.json` and `presets/platforms/*.json` with its source, so it can be updated without code changes.

## Rules and their sources

| Rule | Value | Source |
| --- | --- | --- |
| Action-safe margin | 3.5% per side | EBU R95 (2016), ITU-R BT.1848-1 |
| Graphics-safe margin | 5% per side | EBU R95 (2016), ITU-R BT.1848-1 |
| TikTok UI zones (1080x1920) | top 240, bottom 660, sides 120, right buttons 180 wide from y 840 | TikTok In-Feed safe-zone file, measured by socialync.io |
| Reels UI zones | top ~14%, bottom ~35%, sides ~6% | community guides (no official file) |
| Shorts UI zones | same as TikTok | assumption (no official file) |
| Text contrast | ≥ 4.5:1, large text ≥ 3:1 | WCAG 2.2 SC 1.4.3 |
| Flashes | ≤ 3 per second | WCAG 2.2 SC 2.3.1 |
| Reading speed | ≤ ~17 characters per second | Netflix Timed Text Style Guide |
| Time on screen | ≥ 5/6 s, ≤ 7 s per caption | Netflix Timed Text Style Guide |
| Caption lines | ≤ 2; ≤ 42 characters on 16:9 | Netflix Timed Text Style Guide |
| Families and sizes | ≤ 2 families, ≤ 3 sizes per video | Visier convention |
| Simultaneous animations | ≤ 2 entering at once | Visier convention |
| Face margin | 15% of the face box | Visier convention |
| Overlap | text and graphics on screen at the same time must not intersect | Visier convention, enforced by the validator |

## How a slot becomes a box

1. Start from the frame; remove the graphics-safe margin.
2. Remove the platform's full-width and full-height UI bands: the **content area**.
3. Take the slot's column span on the format's grid (6 columns on 9:16, 8 on 1:1, 12 on 16:9).
4. Pick the first type size from the slot's preferred sizes, then smaller ones down to the readable minimum, where the text fits in the allowed lines. If none fits, refuse with a character budget.
5. Anchor the box (top, centre at a given height, or bottom) and clamp it inside the content area.
6. Narrow the box around partial UI zones (the TikTok button column) when possible.
7. If the box covers a face during the clip, use the slot's fallback; if that is also taken, report it.

Try it: `visier layout lower-third-left --platform tiktok --text "Maria Souza" --json`.

## Type scale (fraction of frame height)

display 0.085 · title 0.06 · subtitle 0.04 · caption 0.034 · body 0.03 · minimum 0.022

## Updating the numbers

Platforms change their interfaces. When they do, edit the platform preset (`safeZones.blocked`, `source`, `quality`) and run `pytest tests/test_units.py -k slot`, which checks every slot on every platform stays inside the content area.
