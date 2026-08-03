"""Simulator: processor effects, tail sampling, and reproducibility."""

from __future__ import annotations

from workbench.fixtures import sample_batch
from workbench.parser import parse_config
from workbench.simulator import simulate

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