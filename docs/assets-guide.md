# Assets guide

Put your own material in `workspace/assets/`. Visier never changes these files; corrections are written as copies in `workspace/.visier/fixed/`.

Run `visier assets scan` after adding files. It builds the catalogue the agents use (`workspace/.visier/assets.json`), creates thumbnails, and prints alerts. `visier assets fix` creates corrected copies when a fix is mechanical. The Visier Studio shows every asset with its preview, licence and alerts.

## Folders and recommended formats

| Folder | Best | Also accepted | Why |
| --- | --- | --- | --- |
| `marca/logos` | **SVG** | PNG with transparency, 2000 px or more on the long side | vectors stay sharp when zoomed and animated |
| `marca/brand.json` | colours, fonts, radius (see below) | — | feeds every template and caption preset |
| `fontes` | **OTF or TTF** with an open licence (ideally OFL) | WOFF2 | identical rendering in FFmpeg captions and in HyperFrames |
| `imagens` | **PNG or JPG at 1.5 to 2x the output resolution** (for 1080x1920, about 2000 to 3800 px on the long side) | any common image | room for zoom and Ken Burns without blur |
| `broll` | **MP4 H.264, or ProRes/DNxHR, 1080p or more, same frame rate as the project** | any common video | avoids conversions and frame-rate judder |
| `overlays` | **MOV ProRes 4444 or WebM VP9 with alpha** | PNG sequence | real transparency over the video |
| `lottie` | **Lottie JSON** exported from After Effects with Bodymovin | animated SVG | light and scalable |
| `musica`, `sfx` | **WAV 48 kHz, 24-bit** | MP3 320 kbps | same sample rate as video, no quality loss |
| `luts` | **`.cube`, 33 or 65 points** | — | the format FFmpeg's `lut3d` reads |

## Alerts you may see

| Alert | Meaning | What to do |
| --- | --- | --- |
| `low-resolution` | smaller than the output; will look soft | use a larger file |
| `fake-transparency` | PNG has an alpha channel but no transparent pixels | export again with a transparent background |
| `logo-no-alpha` | logo without transparency | use SVG or PNG with alpha |
| `overlay-no-alpha` | overlay video without alpha | export ProRes 4444 or VP9 with alpha |
| `vfr` | variable frame rate (phones, screen recorders) | `visier assets fix` makes a constant-rate copy |
| `sample-rate` | audio not at 48 kHz | `visier assets fix` resamples a copy |
| `not-lottie` | JSON is not a Lottie animation | export with Bodymovin |
| `corrupt` | the file could not be read | re-export or remove it |
| `heavy` | over 4 GB | trim or transcode before using |
| `no-license` | no licence recorded | see below |

## Licences

Record a licence for each file, either in a `licenses.json` in the same folder:

```json
{"trilha.wav": "CC0", "logo.svg": "Own brand", "praia.mp4": "Pexels License, author Ana Lima"}
```

or in a sidecar file `<name>.license` with one line of text. Assets without a licence still work, but every export lists them in its `manifest.json` and the reviewer flags them. Copyrighted music can get a video muted, blocked or demonetized.

## brand.json

```json
{
  "colors": {"primary": "#2563EB", "secondary": "#F59E0B", "text": "#FFFFFF", "textOnPrimary": "#FFFFFF", "surface": "#0F172A"},
  "fonts": {"title": "Inter", "body": "Inter"},
  "radius": 0.012
}
```

Fonts named here must exist in `workspace/assets/fontes/` (or be installed on the system). `radius` is a fraction of the frame height.
