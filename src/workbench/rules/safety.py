"""Safety and cost rules: guardrails that keep a Collector stable and affordable."""

from __future__ import annotations

from workbench.graph import processor_order
from workbench.model import CollectorConfig, Pipeline
from workbench.rules.base import Finding, Severity


def rule_missing_memory_limiter(config: CollectorConfig) -> list[Finding]:
    """Without memory_limiter, a Collector under load can OOM and drop everything."""
    out = []
    for p in config.pipelines:
        types = processor_order(p)
        if "memory_limiter" not in types:
            out.append(Finding(
                rule_id="SAF001", severity=Severity.HIGH,
                title="Pipeline has no memory_limiter",
                detail=f"Pipeline '{p.label}' has no memory_limiter processor. Under load "
                       f"the Collector can exhaust memory and crash.",
                location=p.label,
                remediation="Add a memory_limiter processor, ordered first in the pipeline.",
            ))
    return out


def rule_memory_limiter_not_first(config: CollectorConfig) -> list[Finding]:
    """memory_limiter must run before other processors to shed load early."""
    out = []
    for p in config.pipelines:
        types = processor_order(p)
        if "memory_limiter" in types and types[0] != "memory_limiter":
            out.append(Finding(
                rule_id="SAF002", severity=Severity.MEDIUM,
                title="memory_limiter is not the first processor",
                detail=f"In pipeline '{p.label}', memory_limiter runs after other "
                       f"processors, so load is not shed before work is done on it.",
                location=p.label,
                remediation="Move memory_limiter to the front of the processor list.",
            ))
    return out


def _exporters_batch(config: CollectorConfig, pipeline: Pipeline) -> bool:
    """True when every network exporter in the pipeline batches in its sending queue."""
    settings = [config.exporters[e.raw].settings for e in pipeline.exporters
                if e.raw in config.exporters and e.type not in ("debug", "logging", "file")]
    queues = [s.get("sending_queue") for s in settings]
    return bool(queues) and all(isinstance(q, dict) and "batch" in q for q in queues)


def rule_missing_batch(config: CollectorConfig) -> list[Finding]:
    """Without batching, the Collector makes many small exports. Either the batch
    processor or batching in the exporter's sending queue satisfies this."""
    out = []
    for p in config.pipelines:
        if "batch" not in processor_order(p) and not _exporters_batch(config, p):
            out.append(Finding(
                rule_id="SAF003", severity=Severity.MEDIUM,
                title="Pipeline does not batch",
                detail=f"Pipeline '{p.label}' has no batch processor and its exporters do not "
                       f"set sending_queue.batch, causing many small "
                       f"exports that increase load and egress cost.",
                location=p.label,
                remediation="Set sending_queue.batch on the exporter, or add a batch processor "
                            "near the end of the pipeline.",
            ))
    return out


def rule_batch_before_memory_limiter(config: CollectorConfig) -> list[Finding]:
    """batch before memory_limiter buffers data the limiter should have shed."""
    out = []
    for p in config.pipelines:
        types = processor_order(p)
        if ("batch" in types and "memory_limiter" in types
                and types.index("batch") < types.index("memory_limiter")):
            out.append(Finding(
                    rule_id="SAF004", severity=Severity.MEDIUM,
                    title="batch runs before memory_limiter",
                    detail=f"In pipeline '{p.label}', batch precedes memory_limiter, so data "
                           f"is buffered before load is shed.",
                    location=p.label,
                    remediation="Order memory_limiter before batch.",
                ))
    return out


SAFETY_RULES = [
    rule_missing_memory_limiter,
    rule_memory_limiter_not_first,
    rule_missing_batch,
    rule_batch_before_memory_limiter,
]