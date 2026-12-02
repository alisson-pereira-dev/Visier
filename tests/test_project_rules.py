"""project/CLAUDE.md is what lands in the user's folder: it sets how the Producer talks and who approves (spec 005)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = (ROOT / "project" / "CLAUDE.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", RULES, re.S | re.M)
    assert match, f"no '## {title}' section"
    return match.group(1)


def test_how_you_talk_covers_each_rule():
    talk = section("How you talk")
    for rule in (
        "At most 5 lines",
        "One question at a time",
        "(recommended)",
        "No jargon",
        "the text covered the face",
        "`0:07`",
        "workspace/jobs/<job>/report.md",
        "Same language as the user",
        "informal and clear",
    ):
        assert rule in talk, rule


def test_visier_approve_is_the_users_action():
    assert "Never run it yourself" in section("How you talk")
    assert "the user gives by running `visier approve` themselves" in section("Contracts")


def test_the_job_skill_does_not_tell_the_producer_to_run_approve():
    skill = (ROOT / ".claude" / "skills" / "process-job" / "SKILL.md").read_text(encoding="utf-8")
    assert "ask the user to run `visier approve" in skill.lower()
    assert "never run it for them" in skill
    assert "Record the answer with `visier approve" not in skill


def test_every_other_section_is_still_there():
    for title in ("Contracts", "Team", "Useful commands"):
        assert section(title).strip()
