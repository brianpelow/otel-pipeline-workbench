"""Deterministic models of what each processor does to telemetry.

Each modeled processor is a pure function: given its settings and a list of
items, it returns the items that survive plus a record of what it removed or
changed. The simulator chains these in pipeline order.

These are FAITHFUL BUT SIMPLIFIED models of real processor behavior -- enough to
answer 'what does this config do to my telemetry' without being a full Collector.
A processor type we do not model is a pass-through that is reported as
un-simulated, so the simulator never silently pretends to model something it does
not. Honesty about coverage is the same discipline as the chaos engine's blind
spot.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from workbench.telemetry import TelemetryItem


@dataclass
class ProcessorEffect:
    """What one processor did to the items passing through it."""

    processor_type: str
    items_in: int
    items_out: int
    dropped_ids: list[str] = field(default_factory=list)
    modified_ids: list[str] = field(default_factory=list)
    modeled: bool = True
    note: str = ""

    @property
    def dropped(self) -> int:
        return len(self.dropped_ids)


def _apply_filter(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """A simplified filter: drops items whose name matches a configured
    drop-list under settings like {'drop_names': [...]}. Real filter uses OTTL;
    we model the common 'drop by name' intent deterministically."""
    drop_names = set((settings or {}).get("drop_names", []))
    kept, dropped = [], []
    for it in items:
        if it.name in drop_names:
            dropped.append(it.item_id)
        else:
            kept.append(it)
    return kept, ProcessorEffect("filter", len(items), len(kept), dropped_ids=dropped,
                                 note="modeled: drop by name")


def _apply_tail_sampling(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """Deterministic tail sampling: keep all errors and slow items, and a fixed
    fraction of the rest chosen by a stable hash so the result is reproducible.
    Models the 2026 best practice: keep 100% of error/high-latency, sample the
    happy path."""
    latency_ms = (settings or {}).get("latency_threshold_ms", 1000)
    keep_fraction_pct = (settings or {}).get("probabilistic_percent", 10)
    kept, dropped = [], []
    for it in items:
        is_error = it.status == "error"
        is_slow = it.duration_ms >= latency_ms
        if is_error or is_slow:
            kept.append(it)
            continue
        # Stable, deterministic sampling by hashing the id (not Python's
        # per-process-salted hash, so results reproduce across runs).
        digest = hashlib.sha256(it.item_id.encode()).hexdigest()
        bucket = int(digest[:8], 16) % 100
        if bucket < keep_fraction_pct:
            kept.append(it)
        else:
            dropped.append(it.item_id)
    return kept, ProcessorEffect("tail_sampling", len(items), len(kept), dropped_ids=dropped,
                                 note=f"kept all errors/slow, {keep_fraction_pct}% of the rest")


def _apply_attributes(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """Models attribute mutation: settings {'delete': [...], 'set': {k: v}}."""
    to_delete = set((settings or {}).get("delete", []))
    to_set = (settings or {}).get("set", {})
    modified = []
    for it in items:
        changed = False
        for k in to_delete:
            if k in it.attributes:
                del it.attributes[k]; changed = True
        for k, v in to_set.items():
            it.attributes[k] = v; changed = True
        if changed:
            modified.append(it.item_id)
    return items, ProcessorEffect("attributes", len(items), len(items), modified_ids=modified,
                                  note="modeled: set/delete attributes")


def _apply_batch(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """batch does not drop or change items; it groups them. For flow simulation
    it is a pass-through with a note."""
    return items, ProcessorEffect("batch", len(items), len(items),
                                  note="groups items; no drop or mutation")


def _apply_memory_limiter(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """memory_limiter drops under pressure; with no live pressure in simulation
    it passes through, noted as load-dependent."""
    return items, ProcessorEffect("memory_limiter", len(items), len(items),
                                  note="pass-through in simulation (drops only under live memory pressure)")


# Registry of modeled processors. Types absent here are pass-through + flagged.
MODELED = {
    "filter": _apply_filter,
    "tail_sampling": _apply_tail_sampling,
    "attributes": _apply_attributes,
    "transform": _apply_attributes,  # modeled as attribute mutation for our purposes
    "batch": _apply_batch,
    "memory_limiter": _apply_memory_limiter,
}


def apply_processor(proc_type: str, items: list[TelemetryItem],
                    settings: dict) -> tuple[list[TelemetryItem], ProcessorEffect]:
    """Apply one processor by type. Unknown types pass through, flagged as un-modeled."""
    fn = MODELED.get(proc_type)
    if fn is None:
        return items, ProcessorEffect(
            proc_type, len(items), len(items), modeled=False,
            note="not modeled; treated as pass-through. Its real effect is not simulated.",
        )
    # Operate on copies so the original batch is not mutated across pipelines.
    working = [it.copy() for it in items]
    return fn(working, settings)