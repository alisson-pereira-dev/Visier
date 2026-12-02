"""knowledge/rules.yaml and its schema (spec 017): structure, unique ids, a source for every rule."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from visier import rules
from visier.errors import ValidationFailed, VisierError

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def doc() -> dict[str, Any]:
    """The real rules document, to be broken one way at a time."""
    return copy.deepcopy(yaml.safe_load((ROOT / "knowledge" / "rules.yaml").read_text(encoding="utf-8")))


def problems_of(data: Any) -> str:
    return "\n".join(rules.validate_rules(data))


def test_the_real_rules_file_is_valid():
    rs = rules.load_rules()
    assert rs.version.count(".") == 2 and len(rs.rules) > 0
    assert len({r.id for r in rs.rules}) == len(rs.rules)
    assert all(r.source.strip() for r in rs.rules), "every rule says where it comes from"
    assert {r.check for r in rs.rules} <= set(rules.CHECKS)


def test_every_owner_is_an_agent_that_exists():
    agents = {p.stem for p in (ROOT / ".claude" / "agents").glob("*.md")}
    owners = {r.owner for r in rules.load_rules().rules}
    assert owners <= agents, f"unknown owners: {sorted(owners - agents)}"


def test_the_schema_accepts_the_real_document(doc):
    assert rules.validate_rules(doc) == []


def test_ids_must_be_unique(doc):
    doc["rules"][1]["id"] = doc["rules"][0]["id"]
    out = problems_of(doc)
    assert f"{doc['rules'][0]['id']}: id used 2 times, ids must be unique" in out


@pytest.mark.parametrize("field", ["id", "area", "rule", "params", "check", "severity", "owner", "source"])
def test_every_field_is_required(doc, field):
    del doc["rules"][3][field]
    out = problems_of(doc)
    assert f"'{field}' is a required property" in out


def test_top_level_fields_are_required(doc):
    assert "'version' is a required property" in problems_of({"rules": doc["rules"]})
    assert "'rules' is a required property" in problems_of({"version": "0.2.0"})
    assert "is not of type 'object'" in problems_of(["not", "a", "document"])
    assert "should be non-empty" in problems_of({"version": "0.2.0", "rules": []})


@pytest.mark.parametrize("bad", ["visual", "Machine", "", None, 3])
def test_check_is_machine_agent_or_token(doc, bad):
    doc["rules"][0]["check"] = bad
    assert "is not one of ['machine', 'agent', 'token']" in problems_of(doc)


@pytest.mark.parametrize("good", ["machine", "agent", "token"])
def test_each_check_kind_is_accepted(doc, good):
    doc["rules"][0]["check"] = good
    assert rules.validate_rules(doc) == []


@pytest.mark.parametrize("bad", ["", "   ", "\n"])
def test_source_cannot_be_empty(doc, bad):
    doc["rules"][2]["source"] = bad
    assert "source" in problems_of(doc)


def test_source_must_be_text(doc):
    doc["rules"][2]["source"] = None
    assert "None is not of type 'string'" in problems_of(doc)


def test_severity_area_and_id_format_are_checked(doc):
    doc["rules"][0]["severity"] = "info"
    doc["rules"][1]["area"] = "audio"
    doc["rules"][2]["id"] = "lay-axis-1"
    out = problems_of(doc)
    assert "'info' is not one of ['error', 'warn']" in out
    assert "'audio' is not one of" in out
    assert "'lay-axis-1' does not match" in out


def test_unknown_fields_and_wrong_types_are_caught(doc):
    doc["rules"][0]["tolerance"] = 12  # a typo for params
    doc["rules"][1]["params"] = [1, 2]
    out = problems_of(doc)
    assert "Additional properties are not allowed ('tolerance' was unexpected)" in out
    assert "is not of type 'object'" in out


def test_a_problem_names_the_rule(doc):
    doc["rules"][4]["severity"] = "fatal"
    assert f"{doc['rules'][4]['id']} (rules.4.severity)" in problems_of(doc)


def test_load_rules_lists_the_problems_in_the_error(tmp_path: Path, doc):
    doc["rules"][0]["check"] = "visual"
    doc["rules"][1]["id"] = doc["rules"][0]["id"]
    f = tmp_path / "rules.yaml"
    f.write_text(yaml.safe_dump(doc), encoding="utf-8")
    with pytest.raises(ValidationFailed) as err:
        rules.load_rules(f)
    assert err.value.code == "rules_invalid" and "2 problem(s)" in err.value.message
    assert len(err.value.details["problems"]) == 2


def test_load_rules_reports_bad_yaml_and_a_missing_file(tmp_path: Path):
    bad = tmp_path / "rules.yaml"
    bad.write_text("rules: [unclosed", encoding="utf-8")
    with pytest.raises(ValidationFailed) as err:
        rules.load_rules(bad)
    assert err.value.code == "rules_invalid" and "not valid YAML" in err.value.message
    with pytest.raises(ValidationFailed) as err:
        rules.load_rules(tmp_path / "nope.yaml")
    assert err.value.code == "rules_missing"


def test_select_filters_by_area_owner_check_and_severity():
    rs = rules.load_rules()
    layout = rs.select(area="layout")
    assert layout and {r.area for r in layout} == {"layout"}
    assert {r.owner for r in rs.select(owner="sound-designer")} == {"sound-designer"}
    assert {r.check for r in rs.select(check="token")} == {"token"}
    both = rs.select(area="captions", check="machine", severity="error")
    assert both and all(r.area == "captions" and r.check == "machine" and r.severity == "error" for r in both)
    assert rs.select(area="layout", owner="sound-designer") == []


def test_get_finds_a_rule_and_suggests_near_ids_for_a_typo():
    rs = rules.load_rules()
    assert rs.get("LAY-AXIS-01").area == "layout"
    with pytest.raises(VisierError) as err:
        rs.get("LAY-AXIS-1")
    assert err.value.code == "rule_not_found" and "LAY-AXIS-01" in err.value.message
    assert "visier rules" in err.value.fix
