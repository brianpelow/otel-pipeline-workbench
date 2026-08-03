"""The pipeline simulator: walk telemetry through a config's pipelines.

For each pipeline, the simulator takes the sample items for that signal and runs
them through the pipeline's processors in declared order, recording each
processor's effect. The result answers the question a platform team actually
has: given this config and this kind of traffic, what comes out, what got
dropped, and by which processor.

Deterministic: same config + same sample => same result, every time. That is
what makes it usable as a regression check on a config change ('did my new
sampling policy drop more than I expected?').
"""

from __future__ import annotations

from dataclasses import dataclass, field

from workbench.model import CollectorConfig, Pipeline
from workbench.processors import ProcessorEffect, apply_processor
from workbench.telemetry import TelemetryBatch, TelemetryItem


@dataclass
class PipelineSimulation:
    pipeline: str
    signal: str
    items_in: int
    items_out: int
    effects: list[ProcessorEffect] = field(default_factory=list)
    surviving_ids: list[str] = field(default_factory=list)

    @property
    def dropped(self) -> int:
        return self.items_in - self.items_out

    @property
    def retention_pct(self) -> float:
        return round(100 * self.items_out / self.items_in, 1) if self.items_in else 100.0

    @property
    def unmodeled_processors(self) -> list[str]:
        return [e.processor_type for e in self.effects if not e.modeled]

    def to_dict(self) -> dict:
        return {
            "pipeline": self.pipeline,
            "signal": self.signal,
            "items_in": self.items_in,
            "items_out": self.items_out,
            "dropped": self.dropped,
            "retention_pct": self.retention_pct,
            "unmodeled_processors": self.unmodeled_processors,
            "effects": [
                {
                    "processor": e.processor_type,
                    "in": e.items_in,
                    "out": e.items_out,
                    "dropped": e.dropped,
                    "modeled": e.modeled,
                    "note": e.note,
                }
                for e in self.effects
            ],
        }


@dataclass
class SimulationResult:
    simulations: list[PipelineSimulation] = field(default_factory=list)

    def to_dict(self) -> dict:
        total_in = sum(s.items_in for s in self.simulations)
        total_out = sum(s.items_out for s in self.simulations)
        return {
            "total_items_in": total_in,
            "total_items_out": total_out,
            "total_dropped": total_in - total_out,
            "overall_retention_pct": round(100 * total_out / total_in, 1) if total_in else 100.0,
            "pipelines": [s.to_dict() for s in self.simulations],
        }


def _resolve_settings(config: CollectorConfig, proc_raw: str) -> dict:
    comp = config.processors.get(proc_raw)
    return comp.settings if comp else {}


def simulate_pipeline(config: CollectorConfig, pipeline: Pipeline,
                      items: list[TelemetryItem]) -> PipelineSimulation:
    sim = PipelineSimulation(
        pipeline=pipeline.label, signal=pipeline.signal.value, items_in=len(items),
        items_out=len(items),
    )
    current = items
    for proc_ref in pipeline.processors:
        settings = _resolve_settings(config, proc_ref.raw)
        current, effect = apply_processor(proc_ref.type, current, settings)
        sim.effects.append(effect)
    sim.items_out = len(current)
    sim.surviving_ids = [it.item_id for it in current]
    return sim


def simulate(config: CollectorConfig, batch: TelemetryBatch) -> SimulationResult:
    result = SimulationResult()
    for pipeline in config.pipelines:
        items = batch.for_signal(pipeline.signal)
        if not items:
            continue
        result.simulations.append(simulate_pipeline(config, pipeline, items))
    return result