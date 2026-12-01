---
name: tool-faster-whisper
description: Transcription in Visier with faster-whisper - model choice per machine, word timestamps and their limits, VAD, languages, provided subtitles, and how to read the compact transcript. Load when transcribing, choosing a model, or when cuts land on the wrong word.
---

# Transcription (faster-whisper)

The ingest transcribes locally with faster-whisper (MIT), a CTranslate2 reimplementation of Whisper that runs int8 on CPU. No audio leaves the machine.

## Model per machine

| Profile (`visier doctor`) | Model | Notes |
| --- | --- | --- |
| leve | `small` | the official benchmark: 13 min of audio in about 2 min on an 8-thread CPU, under 1 GB RAM (int8) |
| padrao | `medium` or `distil-large-v3` | better names and punctuation |
| completo | `large-v3` | best accuracy; slow on CPU without a GPU |

Override with `visier ingest <input> --model <name>` or `transcription.model` in `visier.config.json`. The first use downloads the model from Hugging Face; `visier install` does this once.

## Settings the engine uses

- `word_timestamps=True`: needed for word-safe cuts and karaoke captions.
- `vad_filter=True` (Silero VAD): skips silence, avoids hallucinated text in pauses.
- `condition_on_previous_text=False`: prevents repetition loops on long audio.
- `compute_type="int8"`: the fastest CPU mode with little loss.
- Language: auto-detected; force it with `--language pt` when the first seconds are music or another language.

## Limits you must know

- **Word timestamps are approximate.** Whisper word boundaries can be off by 100 to 300 ms, and pauses are often absorbed into the duration of the neighbouring word. Visier compensates: cuts snap to word boundaries with padding from the rhythm profile, and silence comes from the audio (`silencedetect`), not from the transcript. When a cut clips a word onset, raise `padBefore` in the rhythm or keep the neighbouring word.
- **Repeated takes collapse.** On footage with many retakes, Whisper may transcribe one instance of a repeated line. Use `--best-take` with a script, and check timecodes on the contact sheet before trusting them.
- **Names and jargon.** Keep a glossary in the channel profile; the caption designer fixes spelling against it.

## Provided subtitles

If the input package has an `.srt`/`.vtt`/`.ass`, the ingest checks how much of the subtitle time falls on detected speech. With 60% or more, the subtitle becomes the transcript (word times spread by length, marked `approximateWords`) and transcription is skipped. Below that, it transcribes and records `subtitleRejected` in `media_index.json`.

## The compact transcript

`jobs/<id>/transcript/s1/compact.txt`, one line per segment:

```
[s0012 00:01:03] e foi aí que eu percebi que o problema era outro
```

Use segment ids (`s0012`) or spans (`s0012..s0020`) to tell the engine what to keep or remove. Word ids (`s0012w003`) are in `words.json` when you need one word. `visier transcript <job> --start 60 --end 120` prints a range without reading the whole file.

## Sources

- SYSTRAN/faster-whisper README and benchmarks: https://github.com/SYSTRAN/faster-whisper (checked 2026-12-01)
- louisedesadeleer/cut-video (Tella, MIT), commit a5a87a6: field report on Whisper word-timing error and collapsed retakes.
