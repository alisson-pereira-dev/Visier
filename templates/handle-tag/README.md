# Handle tag

Small persistent tag with the creator's handle in a top corner. Brand signature for social clips.

- Category: social-frame
- Slots: `corner-top-left`, `corner-top-right`
- Duration: 2.0 to 600.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `handle` | text | yes | 28 |  | @name |
| `accent` | color | no |  | brand.primary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
