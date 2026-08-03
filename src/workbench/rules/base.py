"""Finding model shared by all rule packs."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        return {"critical": 4, "high": 3, "medium": 2, "low": 1}[self.value]


@dataclass(frozen=True)
class Finding:
    """One linter finding: what, where, how bad, and how to fix it."""

    rule_id: str
    severity: Severity
    title: str
    detail: str
    location: str          # pipeline or component the finding applies to
    remediation: str

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "title": self.title,
            "detail": self.detail,
            "location": self.location,
            "remediation": self.remediation,
        }