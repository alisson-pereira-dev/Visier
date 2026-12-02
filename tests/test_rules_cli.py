"""`visier rules` and `visier rules show <ID>` (spec 017), and the rules file being packaged with the wheel."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

import pytest
import yaml

from visier import rules
from visier.cli import main

ROOT = Path(__file__).resolve().parents[1]


def run_json(capsys, *args: str) -> dict:
    capsys.readouterr()
    assert main(["--json", "--root", str(ROOT), "rules", *args]) == 0
    return json.loads(capsys.readouterr().out)


def test_rules_lists_every_rule(capsys):
    data = run_json(capsys)
    rs = rules.load_rules()
    assert data["count"] == len(rs.rules) and data["version"] == rs.version
    assert [r["id"] for r in data["rules"]] == [r.id for r in rs.rules]
    assert set(data["rules"][0]) == {"id", "area", "rule", "params", "check", "severity", "owner", "source"}


def test_rules_filters_by_area_owner_check_and_severity(capsys):
    assert {r["area"] for r in run_json(capsys, "--area", "captions")["rules"]} == {"captions"}
    assert {r["owner"] for r in run_json(capsys, "--owner", "sound-designer")["rules"]} == {"sound-designer"}
    assert {r["check"] for r in run_json(capsys, "--check", "token")["rules"]} == {"token"}
    assert {r["severity"] for r in run_json(capsys, "--severity", "warn")["rules"]} == {"warn"}
    both = run_json(capsys, "--area", "layout", "--check", "machine")["rules"]
    assert both and all(r["area"] == "layout" and r["check"] == "machine" for r in both)
    assert run_json(capsys, "--area", "layout", "--owner", "sound-designer")["count"] == 0


def test_rules_text_output_has_one_block_per_rule_and_a_summary(capsys):
    capsys.readouterr()
    assert main(["--root", str(ROOT), "rules", "--area", "sound"]) == 0
    out = capsys.readouterr().out
    assert "SND-MIX-01" in out and "SND-SFX-01" in out and "LAY-AXIS-01" not in out
    assert out.strip().endswith("2 of " + str(len(rules.load_rules().rules)) + " rules (area=sound)")


def test_rules_show_prints_text_params_and_source(capsys):
    capsys.readouterr()
    assert main(["--root", str(ROOT), "rules", "show", "LAY-AXIS-01"]) == 0
    out = capsys.readouterr().out
    r = rules.load_rules().get("LAY-AXIS-01")
    assert "LAY-AXIS-01" in out and r.rule in out and "Params:" in out and "tolerance_px: 12" in out
    assert f"Source: {r.source}" in out

    assert main(["--json", "--root", str(ROOT), "rules", "show", "LAY-AXIS-01"]) == 0
    assert json.loads(capsys.readouterr().out) == r.to_dict()


def test_rules_show_accepts_json_after_the_id(capsys):
    capsys.readouterr()
    assert main(["--root", str(ROOT), "rules", "show", "MOT-EASE-01", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["id"] == "MOT-EASE-01"


def test_rules_show_with_a_typo_suggests_the_id_and_exits_2(capsys):
    capsys.readouterr()
    assert main(["--json", "--root", str(ROOT), "rules", "show", "LAY-AXIS-1"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "rule_not_found" and "LAY-AXIS-01" in error["message"]


def test_rules_validate_reports_ok(capsys):
    data = run_json(capsys, "--validate")
    assert data["ok"] is True and data["count"] == len(rules.load_rules().rules)


def test_an_invalid_rules_file_fails_the_command_with_every_problem(
    tmp_path: Path, capsys, monkeypatch: pytest.MonkeyPatch
):
    doc = yaml.safe_load((ROOT / "knowledge" / "rules.yaml").read_text(encoding="utf-8"))
    doc["rules"][0]["check"] = "visual"
    doc["rules"][1]["source"] = " "
    (tmp_path / "rules.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    monkeypatch.setattr(rules, "knowledge_dir", lambda: tmp_path)
    capsys.readouterr()
    assert main(["--json", "--root", str(ROOT), "rules", "--validate"]) == 2
    error = json.loads(capsys.readouterr().out)["error"]
    assert error["code"] == "rules_invalid" and len(error["details"]["problems"]) == 2


def test_the_wheel_ships_the_rules_and_their_schema():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    force = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert force["knowledge"] == "visier/_data/knowledge"
    assert force["schemas"] == "visier/_data/schemas"
    assert (ROOT / "knowledge" / "rules.yaml").is_file() and (ROOT / "schemas" / "rules.schema.json").is_file()
    assert any(dep.lower().startswith("pyyaml") for dep in pyproject["project"]["dependencies"])
