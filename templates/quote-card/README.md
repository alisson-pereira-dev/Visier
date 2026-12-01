# Quote card

A memorable line from the video set in large type, word by word, with the speaker's name.

- Category: kinetic-text
- Slots: `fullscreen-card`, `title-center`
- Duration: 2.5 to 10.0 s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: 9:16, 4:5, 1:1, 16:9

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
| `quote` | text | yes | 120 |  |  |
| `author` | text | no | 40 |  |  |
| `accent` | color | no |  | brand.secondary |  |

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
