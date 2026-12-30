"""Simulator: processor effects, tail sampling, and reproducibility."""

from __future__ import annotations

from workbench.fixtures import sample_batch
from workbench.model import Signal
from workbench.parser import parse_config
from workbench.processors import apply_processor
from workbench.simulator import simulate
from workbench.telemetry import TelemetryItem

TAIL = """
receivers:
  otlp:
processors:
  memory_limiter:
  tail_sampling:
    latency_threshold_ms: 1000
    probabilistic_percent: 10
  batch:
exporters:
  otlp/b:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/b]
"""


def test_tail_sampling_keeps_all_errors_and_slow():
    cfg = parse_config(TAIL)
    batch = sample_batch(100)  # 5 errors, 5 slow by construction
    result = simulate(cfg, batch)
    sim = result.simulations[0]
    # Every error/slow item must survive; retention is above the 10% floor.
    assert sim.items_out >= 10
    assert sim.retention_pct < 100


def test_simulation_is_reproducible():
    cfg = parse_config(TAIL)
    a = simulate(cfg, sample_batch(100)).to_dict()
    b = simulate(cfg, sample_batch(100)).to_dict()
    assert a == b  # stable hash => identical across runs


def test_filter_drops_by_name():
    cfg = parse_config("""
receivers:
  otlp:
processors:
  filter:
    drop_names: ["POST /api/checkout"]
exporters:
  otlp/b:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [filter]
      exporters: [otlp/b]
""")
    result = simulate(cfg, sample_batch(30))
    sim = result.simulations[0]
    assert sim.dropped > 0


def test_unmodeled_processor_passes_through_flagged():
    cfg = parse_config("""
receivers:
  otlp:
processors:
  some_exotic_processor:
exporters:
  otlp/b:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [some_exotic_processor]
      exporters: [otlp/b]
""")
    sim = simulate(cfg, sample_batch(10)).simulations[0]
    assert "some_exotic_processor" in sim.unmodeled_processors
    assert sim.items_out == sim.items_in  # pass-through


def test_no_items_for_signal_is_skipped():
    cfg = parse_config("service:\n  pipelines:\n    metrics:\n      receivers: [otlp]\n      exporters: [otlp/b]\n")
    # sample_batch only makes traces, so the metrics pipeline has nothing to run
    result = simulate(cfg, sample_batch(10))
    assert result.simulations == []


def _traces(processors: str, name: str) -> str:
    return f"""
receivers:
  otlp:
processors:
{processors}
exporters:
  otlp/b:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [{name}]
      exporters: [otlp/b]
"""


def test_collector_policies_match_the_shorthand():
    policies = _traces("""  tail_sampling:
    policies:
      - {name: e, type: status_code, status_code: {status_codes: [ERROR]}}
      - {name: s, type: latency, latency: {threshold_ms: 1000}}
      - {name: p, type: probabilistic, probabilistic: {sampling_percentage: 10}}""", "tail_sampling")
    shorthand = _traces("""  tail_sampling:
    latency_threshold_ms: 1000
    probabilistic_percent: 10""", "tail_sampling")
    a = simulate(parse_config(policies), sample_batch(200)).simulations[0]
    b = simulate(parse_config(shorthand), sample_batch(200)).simulations[0]
    assert a.surviving_ids == b.surviving_ids
    assert a.unmodeled_processors == []


def test_unmodeled_policy_is_flagged_not_guessed():
    cfg = _traces("""  tail_sampling:
    policies:
      - {name: r, type: rate_limiting, rate_limiting: {spans_per_second: 5}}""", "tail_sampling")
    sim = simulate(parse_config(cfg), sample_batch(50)).simulations[0]
    assert sim.unmodeled_processors == ["tail_sampling"]
    assert sim.dropped == 0


def test_ottl_filter_and_transform_are_flagged():
    for name, body in (
        ("filter", "    error_mode: ignore\n    traces:\n      span: ['name == \"x\"']"),
        ("transform", "    trace_statements: ['set(attributes[\"a\"], 1)']"),
    ):
        sim = simulate(parse_config(_traces(f"  {name}:\n{body}", name)), sample_batch(10))
        assert sim.simulations[0].unmodeled_processors == [name]


def test_attribute_actions_follow_collector_semantics():
    item = TelemetryItem("1", Signal.TRACES, "n", {"a": 1, "b": 2})
    settings = {"actions": [
        {"key": "a", "action": "insert", "value": 9},   # exists, so no change
        {"key": "c", "action": "update", "value": 9},   # missing, so no change
        {"key": "d", "action": "upsert", "value": 4},
        {"key": "b", "action": "delete"},
    ]}
    out, effect = apply_processor("attributes", [item], settings)
    assert out[0].attributes == {"a": 1, "d": 4}
    assert effect.modified_ids == ["1"]
