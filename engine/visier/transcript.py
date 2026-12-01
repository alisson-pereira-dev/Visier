"""Transcripts: word-level data on disk, compact text for LLMs (ADR 0007), subtitle and script import."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .errors import MissingTool, VisierError
from .jsonio import read_json, write_json
from .timeutil import timecode


@dataclass
class Word:
    id: str
    text: str
    start: float
    end: float
    prob: float = 1.0


@dataclass
class Segment:
    id: str
    start: float
    end: float
    text: str
    words: list[Word] = field(default_factory=list)


@dataclass
class Transcript:
    language: str
    source: str  # "whisper:<model>", "subtitle:<file>", "fake"
    segments: list[Segment]
    approximate_words: bool = False

    @property
    def words(self) -> list[Word]:
        return [w for s in self.segments for w in s.words]

    @property
    def duration(self) -> float:
        return self.segments[-1].end if self.segments else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language,
            "source": self.source,
            "approximateWords": self.approximate_words,
            "segments": [asdict(s) for s in self.segments],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transcript:
        segs = [
            Segment(
                id=s["id"],
                start=s["start"],
                end=s["end"],
                text=s["text"],
                words=[Word(**w) for w in s.get("words", [])],
            )
            for s in data["segments"]
        ]
        return cls(data["language"], data["source"], segs, data.get("approximateWords", False))

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        write_json(folder / "words.json", self.to_dict())
        (folder / "compact.txt").write_text(self.compact(), encoding="utf-8")

    @classmethod
    def load(cls, folder: Path) -> Transcript:
        f = folder / "words.json"
        if not f.exists():
            raise VisierError("no_transcript", "This job has no transcript yet.", "Run `visier ingest` first.")
        return cls.from_dict(read_json(f))

    def compact(self) -> str:
        """One line per segment: `[s0012 00:01:03] text`. The cheapest form an LLM can cut from."""
        return "\n".join(f"[{s.id} {timecode(s.start)}] {s.text.strip()}" for s in self.segments) + "\n"

    def segment(self, seg_id: str) -> Segment:
        for s in self.segments:
            if s.id == seg_id:
                return s
        raise VisierError("bad_segment", f"Unknown segment id {seg_id}.", "Use ids from compact.txt.")

    def word(self, word_id: str) -> Word:
        for w in self.words:
            if w.id == word_id:
                return w
        raise VisierError("bad_word", f"Unknown word id {word_id}.", "Use ids from words.json.")


def _ids(segments: list[Segment]) -> list[Segment]:
    """Assign stable ids: s0001.. for segments and s0001w003 for words."""
    for i, seg in enumerate(segments, 1):
        seg.id = f"s{i:04d}"
        for j, w in enumerate(seg.words, 1):
            w.id = f"{seg.id}w{j:03d}"
    return segments


def spread_words(text: str, start: float, end: float) -> list[Word]:
    """Distribute words over a span by character length. Used when timing is per block only."""
    tokens = text.split()
    if not tokens:
        return []
    total = sum(len(t) + 1 for t in tokens)
    words, t = [], start
    for tok in tokens:
        dur = (end - start) * (len(tok) + 1) / total
        words.append(Word(id="", text=tok, start=round(t, 3), end=round(t + dur, 3)))
        t += dur
    return words


# Engines -------------------------------------------------------------------------------------------

Transcriber = Callable[[Path, str, str], Transcript]


def whisper_transcriber(audio: Path, language: str, model: str) -> Transcript:
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise MissingTool(
            "missing_transcriber",
            "faster-whisper is not installed.",
            "Run `pip install 'visier[transcribe]'`, or put a subtitle (.srt/.vtt) next to the video.",
        ) from exc
    m = WhisperModel(model, device="auto", compute_type="int8")
    segments_iter, info = m.transcribe(
        str(audio),
        language=None if language == "auto" else language,
        word_timestamps=True,
        vad_filter=True,
        condition_on_previous_text=False,  # avoids repetition loops on long audio
    )
    segments = []
    for s in segments_iter:
        words = [
            Word("", w.word.strip(), round(w.start, 3), round(w.end, 3), round(w.probability, 3)) for w in s.words or []
        ]
        segments.append(Segment("", round(s.start, 3), round(s.end, 3), s.text.strip(), words))
    return Transcript(info.language, f"whisper:{model}", _ids(segments))


def from_subtitle(path: Path, language: str = "auto") -> Transcript:
    import pysubs2

    subs = pysubs2.load(str(path))
    segments = []
    for ev in subs:
        if ev.is_comment:
            continue
        text = re.sub(r"\s+", " ", ev.plaintext).strip()
        if not text:
            continue
        start, end = ev.start / 1000, ev.end / 1000
        segments.append(Segment("", start, end, text, spread_words(text, start, end)))
    return Transcript(language, f"subtitle:{path.name}", _ids(segments), approximate_words=True)


def subtitle_speech_overlap(tx: Transcript, speech: list[tuple[float, float]]) -> float:
    """Share of subtitle time that falls on detected speech. Low values mean the subtitle is out of sync."""
    covered = total = 0.0
    for seg in tx.segments:
        dur = seg.end - seg.start
        total += dur
        for s, e in speech:
            covered += max(0.0, min(seg.end, e) - max(seg.start, s))
    return covered / total if total else 0.0


# Scripts (roteiros) ---------------------------------------------------------------------------------


def read_script(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".txt", ".md"):
        return path.read_text(encoding="utf-8", errors="replace")
    if ext == ".docx":
        try:
            import docx
        except ImportError as exc:
            raise MissingTool("missing_docx", "python-docx is not installed.", "pip install 'visier[docs]'") from exc
        return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise MissingTool("missing_pdf", "pypdf is not installed.", "pip install 'visier[docs]'") from exc
        return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
    raise VisierError("bad_script", f"Unsupported script format: {ext}", "Use TXT, MD, DOCX or PDF.")


def script_sentences(text: str) -> list[str]:
    """Split a script into spoken sentences, dropping markdown headings and stage directions."""
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or (line.startswith("[") and line.endswith("]")):
            continue
        line = re.sub(r"^[-*>\d.)\s]+", "", line)
        lines.append(line)
    joined = " ".join(lines)
    parts = re.split(r"(?<=[.!?…])\s+", joined)
    return [p.strip() for p in parts if len(p.strip().split()) >= 2]


def normalize(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", text)
