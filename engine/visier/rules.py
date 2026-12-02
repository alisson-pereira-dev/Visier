"""Craft rules (spec 017): knowledge/rules.yaml, validated against schemas/rules.schema.json.

One rule is one decision an agent makes and one way to check it. The engine, the templates, the skills and the
reviewer all cite the rule's id; the numbers live in `params` and nowhere else.
"""

from __future__ import annotations

import difflib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from .errors import ValidationFailed, VisierError
from .jsonio import read_json
from .paths import knowledge_dir, schema_path

RULES_FILE = "rules.yaml"
SCHEMA_FILE = "rules.schema.json"
AREAS = ("motion", "editing", "hook", "type", "captions", "layout", "color", "sound")
CHECKS = ("machine", "agent", "token")
SEVERITIES = ("error", "warn")


@dataclass(frozen=True)
class Rule:
    id: str
    area: str
    rule: str
    params: dict[str, Any]
    check: str
    severity: str
    owner: str
    source: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "area": self.area,
            "rule": self.rule,
            "params": self.params,
            "check": self.check,
            "severity": self.severity,
            "owner": self.owner,
            "source": self.source,
        }


@dataclass
class RuleSet:
    version: str
    rules: list[Rule] = field(default_factory=list)

    def get(self, rule_id: str) -> Rule:
        for r in self.rules:
            if r.id == rule_id:
                return r
        near = difflib.get_close_matches(rule_id.upper(), [r.id for r in self.rules], n=3, cutoff=0.5)
        hint = f" Did you mean {', '.join(near)}?" if near else ""
        raise VisierError(
            "rule_not_found",
            f"There is no rule '{rule_id}'.{hint}",
            "Run `visier rules` to list the ids.",
            {"near": near},
        )

    def select(
        self,
        *,
        area: str | None = None,
        owner: str | None = None,
        check: str | None = None,
        severity: str | None = None,
    ) -> list[Rule]:
        return [
            r
            for r in self.rules
            if (not area or r.area == area)
            and (not owner or r.owner == owner)
            and (not check or r.check == check)
            and (not severity or r.severity == severity)
        ]


def rules_path() -> Path:
    return knowledge_dir() / RULES_FILE


def _where(error_path: Any) -> str:
    parts = list(error_path)
    return ".".join(str(p) for p in parts) if parts else "(file)"


def validate_rules(data: Any) -> list[str]:
    """Every problem with a loaded rules document, as readable lines. Empty means valid."""
    validator = Draft202012Validator(read_json(schema_path(SCHEMA_FILE)))
    problems = []
    for err in sorted(validator.iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path]):
        where = _where(err.absolute_path)
        if isinstance(data, dict) and isinstance(data.get("rules"), list) and len(err.absolute_path) >= 2:
            item = data["rules"][err.absolute_path[1]]
            if isinstance(item, dict) and item.get("id"):
                where = f"{item['id']} ({where})"
        problems.append(f"{where}: {err.message}")
    if isinstance(data, dict) and isinstance(data.get("rules"), list):
        ids = [r.get("id") for r in data["rules"] if isinstance(r, dict) and isinstance(r.get("id"), str)]
        problems += [f"{rid}: id used {n} times, ids must be unique" for rid, n in Counter(ids).items() if n > 1]
    return problems


def load_rules(path: Path | None = None) -> RuleSet:
    """Read and validate the rules. Raises ValidationFailed (code rules_invalid) listing every problem."""
    path = path or rules_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValidationFailed(
            "rules_missing", f"Cannot read {path.name}: {exc}", "Reinstall Visier or restore knowledge/rules.yaml."
        ) from exc
    except yaml.YAMLError as exc:
        raise ValidationFailed("rules_invalid", f"{path.name} is not valid YAML: {exc}", "Fix the syntax.") from exc
    problems = validate_rules(data)
    if problems:
        shown = "; ".join(problems[:5]) + (f"; and {len(problems) - 5} more" if len(problems) > 5 else "")
        raise ValidationFailed(
            "rules_invalid",
            f"{path.name} has {len(problems)} problem(s): {shown}",
            f"Fix them in {path.name} (schema: schemas/{SCHEMA_FILE}).",
            {"problems": problems},
        )
    return RuleSet(data["version"], [Rule(**r) for r in data["rules"]])
