"""Errors that carry a cause and a suggested fix, so agents and people can act on them (RNF-009)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class VisierError(Exception):
    code: str
    message: str
    fix: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        text = f"[{self.code}] {self.message}"
        if self.fix:
            text += f"\n  Fix: {self.fix}"
        return text

    def to_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "fix": self.fix, "details": self.details}


class MissingTool(VisierError):
    pass


class ValidationFailed(VisierError):
    pass


class ReadOnlyViolation(VisierError):
    pass
