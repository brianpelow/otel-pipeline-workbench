"""Build and inspect the pipeline graph from a parsed config.

The graph is the set of pipelines, each a receivers -> processors -> exporters
chain, plus the cross-cutting facts both tools need: which defined components
are actually referenced by some pipeline (and which are orphaned), and whether
every referenced component is defined.

This is pure structure derived from the model -- no judgment. The linter turns
these facts into findings; the simulator walks these chains.
"""

from __future__ import annotations

from dataclasses import dataclass

from workbench.model import CollectorConfig, ComponentKind, Pipeline


@dataclass
class Reference:
    """A component referenced by a pipeline, and whether it is defined."""

    raw: str
    kind: ComponentKind
    pipeline: str
    defined: bool


def referenced_ids(config: CollectorConfig, kind: ComponentKind) -> set[str]:
    """All component ids of a kind referenced by any pipeline."""
    out: set[str] = set()
    for p in config.pipelines:
        refs = {
            ComponentKind.RECEIVER: p.receivers,
            ComponentKind.PROCESSOR: p.processors,
            ComponentKind.EXPORTER: p.exporters,
        }.get(kind, [])
        out.update(r.raw for r in refs)
    return out


def orphaned_components(config: CollectorConfig, kind: ComponentKind) -> set[str]:
    """Components defined but never referenced by any pipeline."""
    return config.defined_ids(kind) - referenced_ids(config, kind)


def undefined_references(config: CollectorConfig) -> list[Reference]:
    """Pipeline references that point at a component that was never defined."""
    out: list[Reference] = []
    for p in config.pipelines:
        for kind, refs in (
            (ComponentKind.RECEIVER, p.receivers),
            (ComponentKind.PROCESSOR, p.processors),
            (ComponentKind.EXPORTER, p.exporters),
        ):
            defined = config.defined_ids(kind)
            if kind is not ComponentKind.PROCESSOR:
                defined |= config.defined_ids(ComponentKind.CONNECTOR)
            for r in refs:
                if r.raw not in defined:
                    out.append(Reference(raw=r.raw, kind=kind, pipeline=p.label, defined=False))
    return out


def processor_order(pipeline: Pipeline) -> list[str]:
    """The processor type sequence for a pipeline, for order-sensitive rules."""
    return [p.type for p in pipeline.processors]