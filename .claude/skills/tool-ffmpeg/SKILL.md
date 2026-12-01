---
name: tool-ffmpeg
description: FFmpeg knowledge for Visier - how the engine uses it, encoders and hardware acceleration, filtergraph rules, and the traps that silently ruin video (VFR, HDR, alpha, keyframe cuts, loudness). Load when diagnosing a render, extending the engine, or explaining an FFmpeg error to the user.
---

# FFmpeg in Visier

Agents do not write FFmpeg commands: the engine builds them from the timeline (ADR 0003). This skill is for understanding errors, reviewing engine output and contributing to `engine/visier/render.py`, `ingest.py` and `qa.py`.

## How the engine uses FFmpeg

| Step | Filter or option | Why |
| --- | --- | --- |
| Proxy | `scale` to 540p short side, x264 `ultrafast`, `-g 15 -keyint_min 15 -sc_threshold 0` | keyframe every 0.5 s: instant seeking in the Studio |
| VFR to CFR | `fps=<rate>` + x264 CRF 16 | phone and screen recordings drift out of sync otherwise |
| Cut | `fps`, `trim`, `setpts=PTS-STARTPTS`, `concat` | frame-exact cuts in one graph, no intermediate files |
| Reframe | `crop` with a per-frame `x` expression, then `scale` | face tracking without extra encodes |
| Camera zoom | `scale=...:eval=frame` with `t`, then `crop` | keyframed zoom; only on clips that have camera keys |
| Overlays | `overlay=...:eof_action=pass:enable='between(t,a,b)'` | B-roll and motion layers |
| Motion with alpha | decode with `-c:v libvpx-vp9` before `-i` | the native VP9 decoder drops the alpha plane |
| Captions | `ass=<file>:fontsdir=<dir>` | libass renders karaoke and styles fast |
| Audio | `atrim`, micro `afade` at each cut, `concat`, `sidechaincompress`, `amix` | clean cuts and music ducking |
| Loudness | `loudnorm` two passes (measure, then `linear=true` with measured values) | hits the target without pumping |
| QA | `blackdetect`, `freezedetect`, `ebur128=peak=true`, `silencedetect` | evidence by timecode |

One final encode only (RNF-006). Intermediates are lossless WAV for audio and VP9-alpha for motion.

## Encoders

- Software default: `libx264 -preset veryfast -crf 20` (presets slower than `veryfast` cost 2 to 3 times the time for little gain on social video; offer `slow` only when asked for best quality).
- Hardware: `h264_nvenc` (NVIDIA), `h264_qsv` (Intel), `h264_amf` (AMD), `h264_videotoolbox` (Apple), `h264_vaapi` (Linux). `visier doctor` tests that each one actually opens a device; a listed encoder can still fail. The engine falls back to x264 when a hardware encode fails.
- Always `-pix_fmt yuv420p` and `-movflags +faststart` for delivery.

## Traps (paraphrased from the community, see Sources)

- **Variable frame rate.** Phones and screen recorders produce VFR. Cutting it directly drifts audio and video. Normalize to CFR first (the ingest does it when `vfr: true`).
- **Stream-copy cuts start on keyframes.** A `-c copy` cut can begin on a frozen or wrong frame. The engine always re-encodes in the single final pass.
- **HDR and Log footage.** iPhone HDR (HLG/PQ) re-encoded on an SDR path looks flat; Log footage looks grey until a LUT is applied. Check `color_transfer` in `ffprobe` and decide with the user (planned: colour stage, phase 2).
- **Alpha is fragile.** Any re-encode to H.264 drops transparency. Overlays must stay VP9 with alpha or ProRes 4444 until the final overlay.
- **Loudness-normalized audio can still clip.** Always limit true peak (`TP=-1`).
- **Captions before scaling.** Burn captions at the output resolution, after crop and scale, or they land off-frame or come out soft.
- **Platform UI covers the frame.** Vertical platforms cover the top, the bottom and a right column. Visier's layout engine keeps text out of those zones (`craft-layout`).
- **Filter argument paths.** In `ass=` and `subtitles=`, a Windows path needs `\:` after the drive letter and forward slashes. The engine escapes this (`_ff_path`).

## Reading FFmpeg errors

Visier errors with code `ffmpeg_failed` include the last FFmpeg lines in `details.stderr`. Usual causes: missing encoder (`Unknown encoder`), corrupt input (`Invalid data found`), a source shorter than the clip (`trim` produces nothing: validate the timeline), or a font not found (libass falls back silently: check `assets/fontes`).

## Versions

Tested with FFmpeg 6.1. Required: libx264, libass; libvpx-vp9 for motion overlays. `visier doctor` checks all three.

## Sources

- FFmpeg filters documentation: https://ffmpeg.org/ffmpeg-filters.html (checked 2026-12-01)
- FFmpeg wiki, H.264 encoding guide: https://trac.ffmpeg.org/wiki/Encode/H.264
- kajisho5/ffmpeg-skill (MIT), `references/gotchas.md`, commit 3d17e37: source of several traps above, rewritten in our words.
- EBU R128 / ITU-R BS.1770 for loudness measurement.
