"""Correctness rules: is the pipeline graph valid and complete."""

from __future__ import annotations

from workbench.graph import orphaned_components, undefined_references
from workbench.model import CollectorConfig, ComponentKind
from workbench.rules.base import Finding, Severity


def rule_undefined_references(config: CollectorConfig) -> list[Finding]:
    """A pipeline references a component that is not defined -- the Collector
    will fail to start."""
    out = []
    for ref in undefined_references(config):
        out.append(Finding(
            rule_id="COR001",
            severity=Severity.CRITICAL,
            title="Pipeline references an undefined component",
            detail=f"Pipeline '{ref.pipeline}' references {ref.kind.value} "
                   f"'{ref.raw}', which is not defined.",
            location=ref.pipeline,
            remediation=f"Define '{ref.raw}' in the {ref.kind.value}s section, "
                        f"or remove the reference.",
        ))
    return out


def rule_pipeline_missing_receiver_or_exporter(config: CollectorConfig) -> list[Finding]:
    """A pipeline with no receiver or no exporter cannot move data."""
    out = []
    for p in config.pipelines:
        if not p.receivers:
            out.append(Finding(
                rule_id="COR002", severity=Severity.CRITICAL,
                title="Pipeline has no receiver",
                detail=f"Pipeline '{p.label}' declares no receivers, so no data enters it.",
                location=p.label,
                remediation="Add at least one receiver to the pipeline.",
            ))
        if not p.exporters:
            out.append(Finding(
                rule_id="COR003", severity=Severity.CRITICAL,
                title="Pipeline has no exporter",
                detail=f"Pipeline '{p.label}' declares no exporters, so data is collected "
                       f"and then discarded.",
                location=p.label,
                remediation="Add at least one exporter to the pipeline.",
            ))
    return out


def rule_orphaned_components(config: CollectorConfig) -> list[Finding]:
    """Components defined but never used -- dead config, often a sign of a typo
    in a pipeline reference."""
    out = []
    for kind in (ComponentKind.RECEIVER, ComponentKind.PROCESSOR, ComponentKind.EXPORTER):
        for orphan in sorted(orphaned_components(config, kind)):
            out.append(Finding(
                rule_id="COR004", severity=Severity.LOW,
                title="Component defined but never used",
                detail=f"{kind.value.capitalize()} '{orphan}' is defined but not "
                       f"referenced by any pipeline.",
                location=orphan,
                remediation=f"Reference '{orphan}' in a pipeline, or remove its definition. "
                            f"If a pipeline should use it, check for a typo in the reference.",
            ))
    return out


def rule_no_pipelines(config: CollectorConfig) -> list[Finding]:
    if not config.pipelines:
        return [Finding(
            rule_id="COR005", severity=Severity.CRITICAL,
            title="No pipelines defined",
            detail="The service block defines no pipelines, so the Collector does nothing.",
            location="service.pipelines",
            remediation="Define at least one pipeline under service.pipelines.",
        )]
    return []


CORRECTNESS_RULES = [
    rule_undefined_references,
    rule_pipeline_missing_receiver_or_exporter,
    rule_orphaned_components,
    rule_no_pipelines,
]