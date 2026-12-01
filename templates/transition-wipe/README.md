# Wipe transition

A colour panel sweeps across the frame and out again, hiding a cut at its midpoint.

- Category: transition
- Slots: `fullscreen-card`
- Duration: 0.5 to 1.6 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `color` | color | no |  | brand.primary |  |
| `direction` | choice | no |  | left |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
