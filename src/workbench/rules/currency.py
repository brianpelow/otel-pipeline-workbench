"""Currency rules: is the config using current conventions and stable components."""

from __future__ import annotations

from workbench.model import CollectorConfig
from workbench.rules.base import Finding, Severity

# Components that were renamed or deprecated. Maps an old type to guidance.
DEPRECATED_COMPONENTS = {
    "logging": "The 'logging' exporter is deprecated; use the 'debug' exporter instead.",
    "jaeger": "The 'jaeger' receiver/exporter is removed; Jaeger accepts OTLP directly.",
    "opencensus": "OpenCensus components are legacy; migrate to OTLP.",
}


def rule_deprecated_components(config: CollectorConfig) -> list[Finding]:
    """Flag components that have been deprecated or removed upstream."""
    out = []
    tables = [config.receivers, config.processors, config.exporters, config.extensions]
    for table in tables:
        for raw, comp in table.items():
            if comp.id.type in DEPRECATED_COMPONENTS:
                out.append(Finding(
                    rule_id="CUR001", severity=Severity.MEDIUM,
                    title="Deprecated component in use",
                    detail=f"'{raw}' uses the deprecated component type '{comp.id.type}'.",
                    location=raw,
                    remediation=DEPRECATED_COMPONENTS[comp.id.type],
                ))
    return out


def rule_profiles_pipeline_is_alpha(config: CollectorConfig) -> list[Finding]:
    """The profiles signal is alpha (2026). Using it in a prod config warrants a note."""
    out = []
    for p in config.pipelines:
        if p.signal.value == "profiles" and config.is_prod:
            out.append(Finding(
                rule_id="CUR002", severity=Severity.LOW,
                title="Profiles pipeline in a production config",
                detail=f"Pipeline '{p.label}' carries the profiles signal, which entered "
                       f"public alpha in 2026 and whose wire format is still changing.",
                location=p.label,
                remediation="Confirm your backend and Collector version support the current "
                            "profiles format, and pin versions, before relying on it in prod.",
            ))
    return out


CURRENCY_RULES = [
    rule_deprecated_components,
    rule_profiles_pipeline_is_alpha,
]