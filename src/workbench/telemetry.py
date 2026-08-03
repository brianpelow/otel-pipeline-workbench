"""A minimal, deterministic telemetry model for simulation.

This is not a full OTLP implementation -- it is the smallest faithful model of
spans, metric points, and log records that lets the simulator reason about what
a pipeline's processors do to them: drop, sample, transform, batch.

Each item carries the handful of fields the modeled processors actually key on
(name, attributes, severity, duration, status) plus an id so the simulator can
report exactly which items survived and which a given processor removed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from workbench.model import Signal


@dataclass
class TelemetryItem:
    """One span, metric point, or log record."""

    item_id: str
    signal: Signal
    name: str
    attributes: dict = field(default_factory=dict)
    # Trace-ish fields (used by tail_sampling and filters); harmless for others.
    duration_ms: float = 0.0
    status: str = "ok"        # ok | error
    severity: str = "info"    # for logs: info | warn | error | debug

    def copy(self) -> TelemetryItem:
        return TelemetryItem(
            item_id=self.item_id, signal=self.signal, name=self.name,
            attributes=dict(self.attributes), duration_ms=self.duration_ms,
            status=self.status, severity=self.severity,
        )

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id, "signal": self.signal.value, "name": self.name,
            "attributes": self.attributes, "duration_ms": self.duration_ms,
            "status": self.status, "severity": self.severity,
        }


@dataclass
class TelemetryBatch:
    """A batch of items entering a pipeline."""

    items: list[TelemetryItem] = field(default_factory=list)

    def for_signal(self, signal: Signal) -> list[TelemetryItem]:
        return [i for i in self.items if i.signal == signal]