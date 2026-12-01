# Lower third (slide)

Name and role over a talking head: accent bar, title and optional subtitle slide in from the side.

- Category: lower-third
- Slots: `lower-third-left`, `lower-third-right`
- Duration: 2.0 to 10.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `title` | text | yes | 36 |  | Person or topic name |
| `subtitle` | text | no | 48 |  | Role or short description |
| `accent` | color | no |  | brand.primary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
