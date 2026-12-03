"""Writes the "Rules you own" section of every .claude/skills/craft-*/SKILL.md and .claude/agents/*.md from
knowledge/rules.yaml (spec 017). A skill lists the rules of its areas; an agent lists the rules it is the owner of.

The section lives between <!-- rules:start --> and <!-- rules:end -->. Everything outside the markers is left as it
is. The first run inserts the section before the first `## ` heading; later runs only replace what is between the
markers, so running it twice changes nothing. (tools/make_agents.py uses the same code, so it never wipes the section.)

    python tools/make_skills_rules.py            write the sections
    python tools/make_skills_rules.py --check    change nothing; exit 1 if a section is out of date
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from visier import rules

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / ".claude" / "skills"
AGENTS_DIR = ROOT / ".claude" / "agents"
START = "<!-- rules:start -->"
END = "<!-- rules:end -->"

# Which rule areas each craft skill owns. Every area of rules.yaml must be owned by some skill.
SKILL_AREAS: dict[str, tuple[str, ...]] = {
    "craft-captions": ("captions",),
    "craft-directing": (),
    "craft-editing": ("editing",),
    "craft-layout": ("layout", "type", "color"),
    "craft-motion-design": ("motion",),
    "craft-sound-design": ("sound",),
    "craft-storytelling": ("hook",),
}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render_section(areas: tuple[str, ...], ruleset: rules.RuleSet, nl: str = "\n") -> str:
    """The whole block, from the start marker to the end marker, with this line ending."""
    lines = [
        START,
        "## Rules you own",
        "",
        "<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->",
        "",
    ]
    chosen = [r for r in ruleset.rules if r.area in areas]
    if not chosen:
        lines.append(
            "This skill owns no numbered rules. The Director judges the team's work against the rules of the other "
            "craft skills (`visier rules` lists them all)."
        )
    else:
        lines.append(f"Areas: {', '.join(areas)}. `visier rules show <ID>` gives the numbers and the source.")
        lines += ["", "| ID | Rule | Check | Owner |", "| --- | --- | --- | --- |"]
        lines += [f"| `{r.id}` | {_cell(r.rule)} | {r.check} · {r.severity} | {r.owner} |" for r in chosen]
    lines += ["", END]
    return nl.join(lines)


def render_agent_section(agent: str, ruleset: rules.RuleSet, nl: str = "\n") -> str:
    """The block for an agent: the rules where it is the owner."""
    lines = [
        START,
        "## Rules you own",
        "",
        "<!-- Generated from knowledge/rules.yaml by tools/make_skills_rules.py. Do not edit between the markers. -->",
        "",
    ]
    mine = [r for r in ruleset.rules if r.owner == agent]
    if not mine:
        lines.append(
            "You own no numbered rules. Your work is still judged against the rules of the craft skills you use."
        )
    else:
        lines.append(
            "You are the owner of these rules: fix them when the QA report or the Reviewer flags them, and report each "
            "one by ID in your delivery. `visier rules show <ID>` gives the numbers and the source."
        )
        lines += ["", "| ID | Rule | Check | Area |", "| --- | --- | --- | --- |"]
        lines += [f"| `{r.id}` | {_cell(r.rule)} | {r.check} · {r.severity} | {r.area} |" for r in mine]
    lines += ["", END]
    return nl.join(lines)


def _insertion_offset(text: str) -> int:
    """Offset of the first `## ` heading outside a code fence (after the front matter), else the end of the text."""
    offset, in_fence = 0, False
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and line.startswith("## "):
            return offset
        offset += len(line)
    return len(text)


def apply_section(text: str, block: str, nl: str) -> str:
    """`text` with the rules section replaced between the markers, or inserted before the first `## ` heading."""
    has_start, has_end = START in text, END in text
    if has_start != has_end or text.count(START) > 1 or text.count(END) > 1:
        raise ValueError(f"expected exactly one pair of {START} / {END} markers")
    if has_start:
        a, b = text.index(START), text.index(END) + len(END)
        if b < a:
            raise ValueError("the end marker comes before the start marker")
        return text[:a] + block + text[b:]
    at = _insertion_offset(text)
    if at >= len(text):
        return text.rstrip("\r\n") + nl + nl + block + nl
    return text[:at] + block + nl + nl + text[at:]


def sync(skills_dir: Path, ruleset: rules.RuleSet, *, check: bool = False) -> list[Path]:
    """Update every craft-*/SKILL.md. Returns the files that changed (or would change, with `check`)."""
    changed = []
    skills = sorted(p for p in skills_dir.glob("craft-*") if (p / "SKILL.md").is_file())
    unknown = [p.name for p in skills if p.name not in SKILL_AREAS]
    if unknown:
        raise SystemExit(f"No area mapping for {', '.join(unknown)}: add it to SKILL_AREAS in {Path(__file__).name}.")
    for skill in skills:
        path = skill / "SKILL.md"
        with path.open(encoding="utf-8", newline="") as fh:  # keep the file's own line endings
            text = fh.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        new = apply_section(text, render_section(SKILL_AREAS[skill.name], ruleset, nl), nl)
        if new != text:
            changed.append(path)
            if not check:
                with path.open("w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    return changed


def sync_agents(agents_dir: Path, ruleset: rules.RuleSet, *, check: bool = False) -> list[Path]:
    """Update every agents/*.md with the rules the agent owns. Returns the files that changed (or would)."""
    changed = []
    for path in sorted(agents_dir.glob("*.md")):
        with path.open(encoding="utf-8", newline="") as fh:
            text = fh.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        new = apply_section(text, render_agent_section(path.stem, ruleset, nl), nl)
        if new != text:
            changed.append(path)
            if not check:
                with path.open("w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    return changed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="change nothing; exit 1 if a section is out of date")
    args = parser.parse_args(argv)
    ruleset = rules.load_rules()
    uncovered = set(rules.AREAS) - {a for areas in SKILL_AREAS.values() for a in areas}
    if uncovered:
        print(f"No craft skill owns the areas: {', '.join(sorted(uncovered))}", file=sys.stderr)
        return 2
    changed = sync(SKILLS_DIR, ruleset, check=args.check) + sync_agents(AGENTS_DIR, ruleset, check=args.check)
    verb = "out of date" if args.check else "updated"
    for path in changed:
        print(f"{verb}: {path.relative_to(ROOT).as_posix()}")
    if args.check and changed:
        print("Run `python tools/make_skills_rules.py` and commit the result.", file=sys.stderr)
        return 1
    print(f"{len(changed)} file(s) {verb}" if changed else "all craft skills and agents are up to date")
    return 0


if __name__ == "__main__":
    sys.exit(main())
