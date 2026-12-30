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


def _not_simulated(proc_type: str, items: list[TelemetryItem], why: str
                   ) -> tuple[list[TelemetryItem], ProcessorEffect]:
    """Pass items through and say that the processor's real effect is unknown."""
    return items, ProcessorEffect(proc_type, len(items), len(items), modeled=False,
                                  note=f"not simulated: {why}. Passed through.")


def _apply_filter(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """Drops items whose name is in {'drop_names': [...]}, a workbench shorthand.

    The real filter processor takes OTTL conditions, which this tool does not
    evaluate. A config written that way is reported as not simulated."""
    if "drop_names" not in (settings or {}):
        return _not_simulated("filter", items, "OTTL conditions are not evaluated")
    drop_names = set(settings["drop_names"] or [])
    kept, dropped = [], []
    for it in items:
        if it.name in drop_names:
            dropped.append(it.item_id)
        else:
            kept.append(it)
    return kept, ProcessorEffect("filter", len(items), len(kept), dropped_ids=dropped,
                                 note="modeled: drop by name")


def _sampling_plan(settings: dict) -> tuple[bool, float | None, float] | str:
    """Read (keep_errors, latency_ms, percent) from a tail_sampling block.

    Understands the Collector's `policies` list for the status_code, latency,
    probabilistic and always_sample types, and the older workbench shorthand
    (latency_threshold_ms, probabilistic_percent). Returns a reason string when
    the block holds something this tool cannot evaluate."""
    settings = settings or {}
    policies = settings.get("policies")
    if policies is None:
        if "latency_threshold_ms" in settings or "probabilistic_percent" in settings:
            return (True, float(settings.get("latency_threshold_ms", 1000)),
                    float(settings.get("probabilistic_percent", 10)))
        return "no policies are configured"
    keep_errors, latency_ms, percent = False, None, 0.0
    for policy in policies or []:
        kind = (policy or {}).get("type")
        body = (policy or {}).get(kind) or {}
        if kind == "status_code":
            if set(body.get("status_codes") or []) != {"ERROR"}:
                return "only the ERROR status code is modeled"
            keep_errors = True
        elif kind == "latency":
            if "upper_threshold_ms" in body:
                return "latency upper_threshold_ms is not modeled"
            threshold = float(body.get("threshold_ms", 0))
            latency_ms = threshold if latency_ms is None else min(latency_ms, threshold)
        elif kind == "probabilistic":
            percent = max(percent, float(body.get("sampling_percentage", 0)))
        elif kind == "always_sample":
            percent = 100.0
        else:
            return f"policy type '{kind}' is not modeled"
    return keep_errors, latency_ms, percent


def _apply_tail_sampling(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """Deterministic tail sampling. A trace is kept if any policy keeps it, as in
    the Collector; the probabilistic share is chosen by a stable hash so the
    result is reproducible."""
    plan = _sampling_plan(settings)
    if isinstance(plan, str):
        return _not_simulated("tail_sampling", items, plan)
    keep_errors, latency_ms, keep_fraction_pct = plan
    kept, dropped = [], []
    for it in items:
        is_error = keep_errors and it.status == "error"
        # The Collector's latency policy keeps traces longer than the threshold.
        is_slow = latency_ms is not None and it.duration_ms >= latency_ms
        if is_error or is_slow:
            kept.append(it)
            continue
        # Stable, deterministic sampling by hashing the id (not Python's
        # per-process-salted hash, so results reproduce across runs).
        digest = hashlib.sha256(it.item_id.encode()).hexdigest()
        bucket = int(digest[:8], 16) % 10000 / 100
        if bucket < keep_fraction_pct:
            kept.append(it)
        else:
            dropped.append(it.item_id)
    return kept, ProcessorEffect("tail_sampling", len(items), len(kept), dropped_ids=dropped,
                                 note="kept "
                                 + ("all errors, " if keep_errors else "")
                                 + (f"traces over {latency_ms:g} ms, " if latency_ms is not None else "")
                                 + f"{keep_fraction_pct:g}% of the rest")


def _apply_attributes(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """Models the Collector's `actions` list (insert, update, upsert and delete with a
    literal value), and the workbench shorthand {'delete': [...], 'set': {k: v}}."""
    settings = settings or {}
    actions = [{"action": "delete", "key": k} for k in settings.get("delete") or []]
    actions += [{"action": "upsert", "key": k, "value": v}
                for k, v in (settings.get("set") or {}).items()]
    actions += settings.get("actions") or []
    if not actions:
        return _not_simulated("attributes", items, "no actions are configured")
    if "include" in settings or "exclude" in settings:
        return _not_simulated("attributes", items, "include and exclude matching is not modeled")
    for a in actions:
        if a.get("action") not in ("insert", "update", "upsert", "delete"):
            return _not_simulated("attributes", items, f"action '{a.get('action')}' is not modeled")
        if "key" not in a or (a["action"] != "delete" and "value" not in a):
            return _not_simulated("attributes", items, "only literal keys and values are modeled")
    modified = []
    for it in items:
        before = dict(it.attributes)
        for a in actions:
            key, exists = a["key"], a["key"] in it.attributes
            if a["action"] == "delete":
                it.attributes.pop(key, None)
            elif a["action"] == "upsert" or exists == (a["action"] == "update"):
                it.attributes[key] = a["value"]
        if it.attributes != before:
            modified.append(it.item_id)
    return items, ProcessorEffect("attributes", len(items), len(items), modified_ids=modified,
                                  note="modeled: set/delete attributes")


def _apply_transform(items: list[TelemetryItem], settings: dict) -> tuple[list, ProcessorEffect]:
    """The transform processor runs OTTL statements, which this tool does not evaluate."""
    return _not_simulated("transform", items, "OTTL statements are not evaluated")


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
    "transform": _apply_transform,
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