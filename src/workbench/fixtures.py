"""Sample telemetry generation for the simulator, deterministic and synthetic.

Produces a reproducible batch of spans/logs with a realistic mix: mostly fast
successful requests, a minority of errors and slow requests. This lets the
simulator demonstrate tail sampling keeping the errors and slow traces while
dropping most of the happy path -- the whole point of tail sampling.
"""

from __future__ import annotations

from workbench.model import Signal
from workbench.telemetry import TelemetryBatch, TelemetryItem


def sample_batch(n_traces: int = 100) -> TelemetryBatch:
    """A deterministic batch: ~5% errors, ~5% slow, the rest fast and healthy."""
    items = []
    for i in range(n_traces):
        is_error = (i % 20 == 0)          # 5% errors
        is_slow = (i % 20 == 1)           # 5% slow
        items.append(TelemetryItem(
            item_id=f"span-{i:04d}",
            signal=Signal.TRACES,
            name="GET /api/orders" if i % 3 else "POST /api/checkout",
            attributes={"http.method": "GET" if i % 3 else "POST"},
            duration_ms=2500.0 if is_slow else 45.0,
            status="error" if is_error else "ok",
        ))
    return TelemetryBatch(items=items)