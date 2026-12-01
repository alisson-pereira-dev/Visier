---
name: strategy-platforms
description: Delivery specs per platform in Visier - format, resolution, frame rate, maximum length, loudness, UI safe zones and upload extras for Reels, TikTok, Shorts, YouTube and square feed, with the source quality of each number. Load when choosing a platform preset or explaining why a layout or length changed.
---

# Platform presets

Presets live in `presets/platforms/<id>.json`. Each safe-zone set records its source and how reliable it is (`measured-from-official-file`, `standard`, `community`, `assumed`). Platforms change their interfaces often; update the preset, not the code.

| id | Format | Size | fps | Max length in preset | Loudness | Safe-zone source |
| --- | --- | --- | --- | --- | --- | --- |
| `reels` | 9:16 | 1080x1920 | 30 | 180 s | -14 LUFS, -1 dBTP | community guides |
| `tiktok` | 9:16 | 1080x1920 | 30 | 600 s | -14 LUFS, -1 dBTP | TikTok In-Feed file (measured) |
| `shorts` | 9:16 | 1080x1920 | 30 | 180 s | -14 LUFS, -1 dBTP | assumed = TikTok |
| `youtube` | 16:9 | 1920x1080 | 30 | none | -14 LUFS, -1 dBTP | EBU R95 |
| `square` | 1:1 | 1080x1080 | 30 | none | -14 LUFS, -1 dBTP | EBU R95 |

Maximum lengths are conservative defaults for recommendation-friendly clips, not hard platform limits; check the platform before relying on them.

## Choosing

- One video, several platforms: make one timeline per platform (`visier timeline draft <job> --platform tiktok`), because safe zones and ideal lengths differ.
- Horizontal source to vertical: `reframe.mode: face` crops to 9:16; picture-in-picture or `fit` (letterbox) when two people must stay in frame.
- 60 fps sources: keep 30 fps unless the content is fast motion (games, sports).

## Upload extras the final render writes

- `.srt` and `.vtt` captions: upload them for accessibility and search.
- `.chapters.txt` for YouTube (from `chapter` markers): paste into the description; YouTube requires the first chapter at 0:00.
- `.manifest.json`: what was used, including assets without licence.

## Originality

Do not upload a video that carries another platform's watermark; edit from the original file. Instagram limits reach of reposted content without meaningful creative input.

## Sources (checked 2026-12-01)

- Safe zones: see `presets/platforms/*.json` (`safeZones.source`).
- Loudness: Production Advice, YouTube reference -14 LUFS since 2019.
- Instagram Original content guidelines (2026).
- EBU R95 / ITU-R BT.1848-1.
