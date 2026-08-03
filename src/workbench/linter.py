"""The linter engine: run all rules, grade the config, order the findings.

Deterministic: same config in, same findings and same grade out. The grade is a
simple, explainable function of finding severities -- no weighting an LLM could
drift. A single critical finding caps the grade at F, because a config that
will not start or transmits in the clear is not a B regardless of how clean the
rest of it is. This mirrors the security-floor principle from the portfolio's
other tools: the worst finding sets the ceiling.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from workbench.model import CollectorConfig
from workbench.rules import ALL_RULES
from workbench.rules.base import Finding, Severity


@dataclass
class LintReport:
    findings: list[Finding] = field(default_factory=list)

    @property
    def total_findings(self) -> int:
        return len(self.findings)

    @property
    def by_severity(self) -> dict[str, int]:
        counts = {s.value: 0 for s in Severity}
        for f in self.findings:
            counts[f.severity.value] += 1
        return counts

    @property
    def grade(self) -> str:
        """A, B, C, D, or F. A critical finding forces F; the mix of the rest
        sets the grade otherwise."""
        c = self.by_severity
        if c["critical"] > 0:
            return "F"
        if c["high"] > 0:
            return "D" if c["high"] > 2 else "C"
        if c["medium"] > 2:
            return "C"
        if c["medium"] > 0:
            return "B"
        if c["low"] > 0:
            return "A"
        return "A"

    @property
    def worst_severity(self) -> str:
        for s in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW):
            if self.by_severity[s.value] > 0:
                return s.value
        return "none"

    def to_dict(self) -> dict:
        return {
            "grade": self.grade,
            "total_findings": len(self.findings),
            "by_severity": self.by_severity,
            "findings": [f.to_dict() for f in self.findings],
        }


def lint(config: CollectorConfig) -> LintReport:
    """Run every rule and return a graded, ordered report."""
    findings: list[Finding] = []
    for rule in ALL_RULES:
        findings.extend(rule(config))

    # Stable ordering: most severe first, then by rule id, then by location.
    findings.sort(key=lambda f: (-f.severity.rank, f.rule_id, f.location))
    return LintReport(findings=findings)