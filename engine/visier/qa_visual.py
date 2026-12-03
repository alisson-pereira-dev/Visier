"""Visual QA (spec 017): the `machine` rules that need the picture, run on the element map of `measure`.

`run()` loads knowledge/rules.yaml, measures a version of the timeline, runs every `machine` rule that is
implemented here and writes `qa/visual.vN.json`. A rule that is not implemented yet is listed as
`not_implemented`, never dropped. Every threshold comes from the rule's `params`; the only fixed value is the width
the type minimums are written for, named in the param itself (`min_px_at_1080w`).
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Any

from . import layout, measure, rules
from .jsonio import write_json
from .timeline import rate_of
from .timeutil import player_time

# The type roles of the layout system, folded into the three roles the minimums are written for.
RULE_ROLE = {"caption": "caption", "body": "body", "subtitle": "body", "title": "title", "display": "title"}


@dataclass
class Finding:
    rule: str
    severity: str
    at: float  # seconds
    element: str
    measured: Any
    expected: Any
    fix_owner: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "at": player_time(self.at),
            "at_s": round(self.at, 2),
            "element": self.element,
            "measured": self.measured,
            "expected": self.expected,
            "fix_owner": self.fix_owner,
            "message": self.message,
        }


@dataclass
class Outcome:
    checked: int = 0  # how many things the rule looked at
    findings: list[Finding] = field(default_factory=list)
    skipped: str = ""  # why the rule could not run


@dataclass
class QAInput:
    tl: dict[str, Any]
    emap: measure.ElementMap
    language: str | None = None  # the language of the speech, for the reading-speed limit


RuleFn = Callable[[rules.Rule, QAInput], Outcome]
IMPLEMENTED: dict[str, RuleFn] = {}


def implements(rule_id: str) -> Callable[[RuleFn], RuleFn]:
    def register(fn: RuleFn) -> RuleFn:
        IMPLEMENTED[rule_id] = fn
        return fn

    return register


def _finding(rule: rules.Rule, at: float, element: str, measured: Any, expected: Any, message: str) -> Finding:
    return Finding(rule.id, rule.severity, at, element, measured, expected, rule.owner, message)


def _text_elements(qa: QAInput) -> list[measure.Element]:
    return [e for e in qa.emap.elements if e.has_text]


def _blocks(qa: QAInput) -> list[dict[str, Any]]:
    track = next((t for t in qa.tl["tracks"] if t["kind"] == "caption" and t.get("enabled", True)), None)
    return list(track["blocks"]) if track else []


def _seconds(qa: QAInput, frames: int) -> float:
    return float(frames / rate_of(qa.tl))


# Layout ------------------------------------------------------------------------------------------------------------


def safe_rect(params: dict[str, Any], width: int, height: int) -> layout.Rect:
    """The rectangle text must stay in: the `universal` one of the rule, or a platform's content area."""
    if params["preset"] != "universal":
        return layout.content_rect(params["preset"], width, height)
    u = params["universal_px"]
    ref_w, ref_h = params["reference_px"]
    w, h = u["w"] * width / ref_w, u["h"] * height / ref_h
    return layout.Rect((width - w) / 2, (height - h) / 2, w, h) if u.get("center") else layout.Rect(0, 0, w, h)


def _rect(box: measure.BBox) -> layout.Rect:
    return layout.Rect(box[0], box[1], box[2] - box[0], box[3] - box[1])


@implements("LAY-SAFE-01")
def lay_safe(rule: rules.Rule, qa: QAInput) -> Outcome:
    area = safe_rect(rule.params, qa.emap.width, qa.emap.height)
    out = Outcome()
    for el in _text_elements(qa):
        out.checked += 1
        for s in el.settled():
            if not area.contains(_rect(s.bbox), tol=1):
                out.findings.append(
                    _finding(
                        rule,
                        s.t,
                        el.id,
                        {"bbox": list(s.bbox)},
                        {"safe_area": [round(area.x), round(area.y), round(area.right), round(area.bottom)]},
                        f"{el.kind} '{el.id}' goes outside the safe area",
                    )
                )
                break
    return out


@implements("LAY-AXIS-01")
def lay_axis(rule: rules.Rule, qa: QAInput) -> Outcome:
    tol = rule.params["tolerance_px"]
    items = [(e, e.resting_bbox()) for e in _text_elements(qa)]
    boxes = [(e, b) for e, b in items if b is not None]
    out = Outcome(checked=len(boxes))
    if len(boxes) < 2:
        return out
    best: tuple[int, str, float, list[tuple[measure.Element, float]]] | None = None
    for axis, pick in (("centre", lambda b: (b[0] + b[2]) / 2), ("left", lambda b: float(b[0]))):
        values = [(e, pick(b)) for e, b in boxes]
        ref = _densest(values, tol)
        off = [(e, v) for e, v in values if abs(v - ref) > tol]
        if best is None or len(off) < best[0]:
            best = (len(off), axis, ref, off)
    assert best is not None
    _n, axis, ref, off = best
    for el, v in off:
        first = el.settled()[0].t
        out.findings.append(
            _finding(
                rule,
                first,
                el.id,
                {"axis": axis, "x": round(v)},
                {"axis": axis, "x": round(ref), "tolerance_px": tol},
                f"{el.kind} '{el.id}' is {abs(round(v - ref))} px off the {axis} axis shared by the other text",
            )
        )
    return out


def _densest(values: list[tuple[measure.Element, float]], tol: float) -> float:
    """The position most elements agree on. Ties go to captions, then to the earliest element."""

    def score(item: tuple[measure.Element, float]) -> tuple[int, int, float]:
        el, v = item
        agree = sum(1 for _e, u in values if abs(u - v) <= tol)
        return agree, 1 if el.kind == "caption" else 0, -el.start

    return max(values, key=score)[1]


@implements("LAY-FACE-01")
def lay_face(rule: rules.Rule, qa: QAInput) -> Outcome:
    if qa.emap.faces is None:
        return Outcome(skipped=qa.emap.faces_note or "faces were not measured")
    pad = rule.params["face_box_padding"]
    out = Outcome()
    hit: dict[str, measure.Sample] = {}
    for fs in qa.emap.faces:
        for el in _text_elements(qa):
            sample = el.near(fs.t)
            if sample is None or not el.start <= fs.t <= el.end:
                continue
            out.checked += 1
            if el.id in hit:
                continue
            for x0, y0, x1, y1 in fs.boxes:
                w, h = x1 - x0, y1 - y0
                face = layout.Rect(x0 - pad * w, y0 - pad * h, w * (1 + 2 * pad), h * (1 + 2 * pad))
                if face.intersects(_rect(sample.bbox)):
                    hit[el.id] = sample
                    out.findings.append(
                        _finding(
                            rule,
                            fs.t,
                            el.id,
                            {"bbox": list(sample.bbox)},
                            {"face": [x0, y0, x1, y1], "padding": pad},
                            f"{el.kind} '{el.id}' covers a face",
                        )
                    )
                    break
    return out


# Type --------------------------------------------------------------------------------------------------------------


@implements("TYP-MIN-01")
def typ_min(rule: rules.Rule, qa: QAInput) -> Outcome:
    minimum = rule.params["min_px_at_1080w"]
    to_reference = rule.params["reference_width_px"] / qa.emap.width
    out = Outcome()
    for el in _text_elements(qa):
        role = RULE_ROLE.get(el.role, "body")
        out.checked += 1
        worst: tuple[float, float] | None = None  # (size at the reference width, time)
        for s in el.settled():
            for line in s.lines:
                size = line.font_px * to_reference
                if size < minimum[role] and (worst is None or size < worst[0]):
                    worst = (size, s.t)
        if worst:
            out.findings.append(
                _finding(
                    rule,
                    worst[1],
                    el.id,
                    {"px_at_1080w": round(worst[0]), "role": role},
                    {"min_px_at_1080w": minimum[role]},
                    f"text of {el.kind} '{el.id}' is about {round(worst[0])} px at 1080 wide, under the {role} minimum",
                )
            )
    return out


def _clusters(sizes: list[float], tol: float) -> list[float]:
    """Sizes that are within `tol` (relative) of the previous one count as one size."""
    groups: list[list[float]] = []
    for s in sorted(sizes):
        if groups and (s - groups[-1][-1]) / groups[-1][-1] <= tol:
            groups[-1].append(s)
        else:
            groups.append([s])
    return [median(g) for g in groups]


@implements("TYP-SIZES-01")
def typ_sizes(rule: rules.Rule, qa: QAInput) -> Outcome:
    tol, limit = rule.params["same_size_tolerance"], rule.params["max_sizes"]
    els = _text_elements(qa)
    times = sorted({round(s.t, 3) for e in els for s in e.samples})
    out = Outcome()
    open_run: tuple[float, float, list[float]] | None = None  # first t, last t, sizes at the worst moment
    for t in times:
        sizes = []
        for e in els:
            s = e.near(t) if e.start <= t <= e.end else None
            sizes += [line.font_px for line in s.lines] if s else []
        if not sizes:
            continue
        out.checked += 1
        groups = _clusters(sizes, tol)
        if len(groups) > limit:
            if open_run and t - open_run[1] <= 1.0:
                worst = groups if len(groups) > len(open_run[2]) else open_run[2]
                open_run = (open_run[0], t, worst)
            else:
                if open_run:
                    out.findings.append(_sizes_finding(rule, open_run, qa, limit))
                open_run = (t, t, groups)
        elif open_run:
            out.findings.append(_sizes_finding(rule, open_run, qa, limit))
            open_run = None
    if open_run:
        out.findings.append(_sizes_finding(rule, open_run, qa, limit))
    return out


def _sizes_finding(rule: rules.Rule, run: tuple[float, float, list[float]], qa: QAInput, limit: int) -> Finding:
    to_reference = rule.params["reference_width_px"] / qa.emap.width
    sizes = [round(g * to_reference) for g in run[2]]
    return _finding(
        rule,
        run[0],
        "frame",
        {"sizes_px_at_1080w": sizes, "count": len(sizes)},
        {"max_sizes": limit},
        f"{len(sizes)} different type sizes on screen at once",
    )


# Captions ----------------------------------------------------------------------------------------------------------


def _text_of(block: dict[str, Any]) -> str:
    return " ".join(block["lines"])


@implements("CAP-CPS-01")
def cap_cps(rule: rules.Rule, qa: QAInput) -> Outcome:
    limits = {k: v for k, v in rule.params.items() if k != "unit"}
    limit = limits.get(qa.language or "", min(limits.values()))  # unknown language: the strictest limit
    out = Outcome()
    for b in _blocks(qa):
        out.checked += 1
        seconds = _seconds(qa, b["duration"])
        text = _text_of(b)
        cps = len(text) / seconds
        if cps > limit:
            out.findings.append(
                _finding(
                    rule,
                    _seconds(qa, b["at"]),
                    b["id"],
                    {"chars_per_second": round(cps, 1), "chars": len(text), "seconds": round(seconds, 2)},
                    {"max_chars_per_second": limit, "language": qa.language or "unknown"},
                    f"caption '{b['id']}' is read at {cps:.0f} characters per second",
                )
            )
    return out


@implements("CAP-DUR-01")
def cap_dur(rule: rules.Rule, qa: QAInput) -> Outcome:
    p = rule.params
    short_form = qa.tl["project"].get("format") == "9:16"
    out = Outcome()
    for b in _blocks(qa):
        out.checked += 1
        seconds = _seconds(qa, b["duration"])
        words = len(_text_of(b).split())
        if short_form:
            need = words * p["short_form_min_s_per_word"]
            bad, expected = seconds < need, {"min_seconds": round(need, 2), "form": "short"}
            why = f"holds {seconds:.2f} s for {words} words"
        else:
            bad = not p["min_s"] <= seconds <= p["max_s"]
            expected, why = (
                {"min_seconds": p["min_s"], "max_seconds": p["max_s"], "form": "long"},
                f"lasts {seconds:.2f} s",
            )
        if bad:
            out.findings.append(
                _finding(
                    rule,
                    _seconds(qa, b["at"]),
                    b["id"],
                    {"seconds": round(seconds, 2), "words": words},
                    expected,
                    f"caption '{b['id']}' {why}",
                )
            )
    return out


@implements("CAP-BREAK-01")
def cap_break(rule: rules.Rule, qa: QAInput) -> Outcome:
    min_words, max_lines = rule.params["min_words_per_line"], rule.params["max_lines"]
    out = Outcome()
    for b in _blocks(qa):
        out.checked += 1
        lines = b["lines"]
        lone = [ln for ln in lines if len(lines) > 1 and len(ln.split()) < min_words]
        if lone or len(lines) > max_lines:
            why = f"a single word alone on a line ('{lone[0]}')" if lone else f"{len(lines)} lines"
            out.findings.append(
                _finding(
                    rule,
                    _seconds(qa, b["at"]),
                    b["id"],
                    {"lines": lines},
                    {"min_words_per_line": min_words, "max_lines": max_lines},
                    f"caption '{b['id']}' has {why}",
                )
            )
    return out


def _words(text: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", text.lower())
    return set(re.findall(r"\w+", "".join(c for c in plain if not unicodedata.combining(c))))


@implements("CAP-DUP-01")
def cap_dup(rule: rules.Rule, qa: QAInput) -> Outcome:
    """A caption repeats what the screen already says. Each block of on-screen text is compared to the caption on its
    own (a title is judged as a title, not blended with its subtitle)."""
    ratio_needed, shared_needed = rule.params["overlap_ratio"], rule.params["min_shared_words"]
    captions = [e for e in qa.emap.elements if e.kind == "caption"]
    on_screen = [e for e in qa.emap.elements if e.kind == "motion" and e.has_text]
    out = Outcome()
    for cap in captions:
        said = _words(cap.text)
        for el in on_screen:
            if min(cap.end, el.end) <= max(cap.start, el.start):
                continue  # not on screen together
            for shown_text in el.texts:
                shown = _words(shown_text)
                if not said or not shown:
                    continue
                out.checked += 1
                common = said & shown
                ratio = len(common) / min(len(said), len(shown))
                if ratio >= ratio_needed and len(common) >= shared_needed:
                    out.findings.append(
                        _finding(
                            rule,
                            max(cap.start, el.start),
                            cap.id,
                            {
                                "overlap": round(ratio, 2),
                                "caption": cap.text,
                                "on_screen": shown_text,
                                "on_screen_element": el.id,
                            },
                            {"overlap_ratio": ratio_needed, "min_shared_words": shared_needed},
                            f"caption '{cap.id}' repeats the on-screen text '{shown_text}' of '{el.id}'",
                        )
                    )
                    break
    return out


# The report --------------------------------------------------------------------------------------------------------


def evaluate(qa: QAInput, ruleset: rules.RuleSet) -> dict[str, Any]:
    """Run every `machine` rule. Rules not implemented yet are listed as such, never dropped."""
    results: list[dict[str, Any]] = []
    findings: list[Finding] = []
    for rule in ruleset.select(check="machine"):
        head = {"rule": rule.id, "severity": rule.severity, "owner": rule.owner}
        fn = IMPLEMENTED.get(rule.id)
        if fn is None:
            results.append({**head, "status": "not_implemented"})
            continue
        out = fn(rule, qa)
        if out.skipped:
            results.append({**head, "status": "skipped", "reason": out.skipped})
            continue
        findings += out.findings
        results.append(
            {**head, "status": "fail" if out.findings else "ok", "checked": out.checked, "failures": len(out.findings)}
        )
    findings.sort(key=lambda f: (f.at, f.rule, f.element))
    errors = sum(1 for f in findings if f.severity == "error")
    counts = {"error": errors, "warn": len(findings) - errors}
    for status in ("skipped", "not_implemented"):
        counts[status] = sum(1 for r in results if r["status"] == status)
    return {
        "version": qa.emap.version,
        "rulesVersion": ruleset.version,
        "frame": {"width": qa.emap.width, "height": qa.emap.height},
        "language": qa.language,
        "passed": errors == 0,
        "counts": counts,
        "rules": results,
        "findings": [f.to_dict() for f in findings],
    }


def run(
    job_dir: Path,
    ws_root: Path,
    tl: dict[str, Any],
    version: int,
    *,
    brand: dict[str, Any] | None = None,
    language: str | None = None,
    detector: measure.FaceDetector | None = None,
    use_opencv: bool = True,
    base_video: Path | None = None,
    progress: measure.Progress | None = None,
) -> dict[str, Any]:
    """Measure a version and check it. Writes `qa/visual.vN.json` in the job and returns the report."""
    ruleset = rules.load_rules()
    emap = measure.build_map(
        job_dir,
        ws_root,
        tl,
        version,
        brand=brand,
        detector=detector,
        use_opencv=use_opencv,
        base_video=base_video,
        progress=progress,
    )
    report = evaluate(QAInput(tl, emap, language), ruleset)
    report["job"] = job_dir.name
    write_json(job_dir / "qa" / f"visual.v{version}.json", report)
    return report
