# End screen

Closing call to action with title and subtitle over a darkened frame.

- Category: end-screen
- Slots: `endscreen-main`
- Duration: 2.0 to 10.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `title` | text | yes | 40 |  | e.g. 'Follow for part 2' |
| `subtitle` | text | no | 48 |  |  |
| `accent` | color | no |  | brand.primary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
