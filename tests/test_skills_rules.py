"""tools/make_skills_rules.py writes the "Rules you own" section of the craft skills, and nothing else (spec 017)."""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path
from types import ModuleType

import pytest

from visier import rules

ROOT = Path(__file__).resolve().parents[1]


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_skills_rules", ROOT / "tools" / "make_skills_rules.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tool = load_tool()


def strip_section(text: str) -> str:
    """The skill as it was before the generator: the block and the blank line after it removed."""
    if tool.START not in text:
        return text
    a, b = text.index(tool.START), text.index(tool.END) + len(tool.END)
    return text[:a] + text[b:].lstrip("\r\n")


@pytest.fixture()
def skills(tmp_path: Path) -> Path:
    """A copy of the real craft skills with the generated sections taken out."""
    dst = tmp_path / "skills"
    for src in (ROOT / ".claude" / "skills").glob("craft-*"):
        shutil.copytree(src, dst / src.name)
        f = dst / src.name / "SKILL.md"
        f.write_text(strip_section(f.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    return dst


def snapshot(folder: Path) -> dict[str, tuple[bytes, int]]:
    return {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(folder.rglob("SKILL.md"))}


@pytest.fixture()
def ruleset() -> rules.RuleSet:
    return rules.load_rules()


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_the_first_run_adds_one_section_to_each_craft_skill(skills: Path, ruleset):
    changed = tool.sync(skills, ruleset)
    assert len(changed) == len(tool.SKILL_AREAS) == 7
    for name in tool.SKILL_AREAS:
        text = read(skills / name / "SKILL.md")
        assert text.count(tool.START) == 1 and text.count(tool.END) == 1
        assert "## Rules you own" in text


def test_running_it_twice_changes_nothing(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    before = snapshot(skills)
    assert tool.sync(skills, ruleset) == []
    assert snapshot(skills) == before, "same bytes and no file touched, not even its mtime"
    assert tool.sync(skills, ruleset, check=True) == []


def test_nothing_outside_the_markers_changes(skills: Path, ruleset):
    original = {p.parent.name: read(p) for p in skills.rglob("SKILL.md")}
    tool.sync(skills, ruleset)
    for name, text in original.items():
        assert strip_section(read(skills / name / "SKILL.md")) == text, f"{name}: only the section was added"


def test_the_section_goes_before_the_first_heading_not_into_a_code_fence(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    text = read(skills / "craft-directing" / "SKILL.md")
    first_heading = text.index("\n## Inputs")
    assert text.index(tool.START) < first_heading and text.index(tool.END) < first_heading
    assert text.count("\n## Rules you own") == 1


def test_a_skill_lists_the_rules_of_its_areas_only(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    for name, areas in tool.SKILL_AREAS.items():
        text = read(skills / name / "SKILL.md")
        for r in ruleset.rules:
            assert (f"| `{r.id}` |" in text) == (r.area in areas), f"{name} / {r.id}"
    layout = read(skills / "craft-layout" / "SKILL.md")
    assert "| `LAY-AXIS-01` | " in layout and "| machine · error | art-director |" in layout
    assert "| `COL-BRAND-01` |" in layout and "| `TYP-MIN-01` |" in layout, "type and colour belong to layout"


def test_the_director_skill_says_it_owns_no_rules(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    text = read(skills / "craft-directing" / "SKILL.md")
    assert "This skill owns no numbered rules" in text and "| ID |" not in text


def with_text(rule: rules.Rule, text: str) -> rules.Rule:
    return rules.Rule(**(rule.to_dict() | {"rule": text}))


def test_a_change_in_the_rules_updates_the_section_and_keeps_your_text(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    f = skills / "craft-sound-design" / "SKILL.md"
    f.write_text(read(f) + "\nMy own note at the end.\n", encoding="utf-8", newline="")
    edited = rules.RuleSet(
        ruleset.version, [with_text(r, "A brand new sentence.") if r.id == "SND-MIX-01" else r for r in ruleset.rules]
    )
    assert tool.sync(skills, edited) == [f]
    text = read(f)
    assert "A brand new sentence." in text and "Voice is loudest" not in text
    assert text.endswith("My own note at the end.\n")


def test_a_hand_edit_inside_the_markers_is_undone(skills: Path, ruleset):
    tool.sync(skills, ruleset)
    f = skills / "craft-captions" / "SKILL.md"
    f.write_text(read(f).replace("CAP-CPS-01", "CAP-HAND-99"), encoding="utf-8", newline="")
    assert tool.sync(skills, ruleset, check=True) == [f]
    assert tool.sync(skills, ruleset) == [f]
    assert "CAP-HAND-99" not in read(f)


def test_crlf_files_keep_their_line_endings(skills: Path, ruleset):
    f = skills / "craft-editing" / "SKILL.md"
    f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    tool.sync(skills, ruleset)
    data = f.read_bytes()
    assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b""), "no bare LF was introduced"
    before = snapshot(skills)
    assert tool.sync(skills, ruleset) == [] and snapshot(skills) == before


def test_pipes_in_a_rule_are_escaped_in_the_table():
    r = rules.Rule("LAY-TST-01", "layout", "Use a | b", {}, "agent", "warn", "art-director", "x")
    section = tool.render_section(("layout",), rules.RuleSet("0.0.0", [r]))
    assert "| Use a \\| b |" in section


def test_markers_must_come_in_a_pair(skills: Path, ruleset):
    f = skills / "craft-layout" / "SKILL.md"
    f.write_text(read(f) + f"\n{tool.START}\n", encoding="utf-8", newline="")
    with pytest.raises(ValueError, match="exactly one pair"):
        tool.sync(skills, ruleset)


def test_a_craft_skill_without_an_area_mapping_is_refused(skills: Path, ruleset):
    shutil.copytree(skills / "craft-layout", skills / "craft-new")
    with pytest.raises(SystemExit, match="craft-new"):
        tool.sync(skills, ruleset)


def test_every_rule_area_belongs_to_some_craft_skill():
    owned = {a for areas in tool.SKILL_AREAS.values() for a in areas}
    assert owned == set(rules.AREAS)


def test_the_skills_in_the_repository_are_up_to_date():
    """If this fails: python tools/make_skills_rules.py, then commit the skills."""
    assert tool.sync(ROOT / ".claude" / "skills", rules.load_rules(), check=True) == []
    assert tool.main(["--check"]) == 0


# Agents -----------------------------------------------------------------------------------------------------------


def load_make_agents() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_agents", ROOT / "tools" / "make_agents.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


make_agents = load_make_agents()


@pytest.fixture()
def agents(tmp_path: Path) -> Path:
    """A copy of the real agents with the generated sections taken out."""
    dst = tmp_path / "agents"
    dst.mkdir()
    for src in (ROOT / ".claude" / "agents").glob("*.md"):
        (dst / src.name).write_text(strip_section(read(src)), encoding="utf-8", newline="")
    return dst


def test_every_agent_gets_the_rules_it_owns(agents: Path, ruleset):
    changed = tool.sync_agents(agents, ruleset)
    assert len(changed) == len(list(agents.glob("*.md"))) == 13
    for path in agents.glob("*.md"):
        text = read(path)
        assert text.count(tool.START) == 1 and "## Rules you own" in text
        mine = {r.id for r in ruleset.rules if r.owner == path.stem}
        listed = {r.id for r in ruleset.rules if f"| `{r.id}` |" in text}
        assert listed == mine, path.stem
        if not mine:
            assert "You own no numbered rules" in text and "| ID |" not in text


def test_an_agent_owns_the_rules_with_its_name_as_owner(agents: Path, ruleset):
    tool.sync_agents(agents, ruleset)
    art = read(agents / "art-director.md")
    assert "| `LAY-AXIS-01` |" in art and "| `COL-BRAND-01` |" in art and "| `MOT-HERO-01` |" in art
    assert "| `CAP-BREAK-01` |" not in art, "that one is the caption designer's"
    assert "| `CAP-BREAK-01` | " in read(agents / "caption-designer.md")


def test_the_agents_section_goes_before_the_shared_rules_and_is_idempotent(agents: Path, ruleset):
    tool.sync_agents(agents, ruleset)
    text = read(agents / "editor.md")
    assert text.index(tool.END) < text.index("## Rules for every Visier agent")
    before = snapshot_md(agents)
    assert tool.sync_agents(agents, ruleset) == []
    assert snapshot_md(agents) == before, "bytes and mtimes unchanged"
    assert tool.sync_agents(agents, ruleset, check=True) == []


def snapshot_md(folder: Path) -> dict[str, tuple[bytes, int]]:
    return {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(folder.glob("*.md"))}


def test_nothing_outside_the_markers_changes_in_an_agent(agents: Path, ruleset):
    original = {p.name: read(p) for p in agents.glob("*.md")}
    tool.sync_agents(agents, ruleset)
    for name, text in original.items():
        assert strip_section(read(agents / name)) == text, name


def test_make_agents_writes_the_section_too_so_it_never_wipes_it(ruleset):
    """The generator of the agents and the one of the rules agree on every byte."""
    for name in make_agents.AGENTS:
        generated = make_agents.render_agent(name, ruleset)
        assert tool.START in generated
        assert generated == read(ROOT / ".claude" / "agents" / f"{name}.md"), f"{name}: run tools/make_agents.py"


def test_the_agents_in_the_repository_are_up_to_date():
    assert tool.sync_agents(ROOT / ".claude" / "agents", rules.load_rules(), check=True) == []
