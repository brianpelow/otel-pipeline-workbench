"""Linter: each rule pack fires on the right defect and grades correctly."""

from __future__ import annotations

from workbench.linter import lint
from workbench.parser import parse_config


def _ids(report):
    return {f.rule_id for f in report.findings}


def test_clean_config_grades_a():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  otlp/backend:
    tls:
      insecure: false
processors:
  memory_limiter:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
""")
    report = lint(cfg)
    assert report.grade == "A"
    assert report.total_findings == 0


def test_undefined_reference_is_critical(_prod=False):
    cfg = parse_config("service:\n  pipelines:\n    traces:\n      receivers: [otlp]\n      exporters: [ghost]\n")
    report = lint(cfg)
    assert "COR001" in _ids(report)
    assert report.grade == "F"


def test_insecure_tls_in_prod_is_critical():
    cfg = parse_config("""
workbench:
  env: prod
receivers:
  otlp:
exporters:
  otlp/b:
    tls:
      insecure: true
processors:
  memory_limiter:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/b]
""")
    report = lint(cfg)
    assert "SEC001" in _ids(report)
    assert report.grade == "F"


def test_missing_memory_limiter_flagged():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  otlp/b:
    tls:
      insecure: false
processors:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/b]
""")
    assert "SAF001" in _ids(lint(cfg))


def test_memory_limiter_ordering_flagged():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  otlp/b:
    tls:
      insecure: false
processors:
  batch:
  memory_limiter:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch, memory_limiter]
      exporters: [otlp/b]
""")
    ids = _ids(lint(cfg))
    assert "SAF002" in ids  # memory_limiter not first
    assert "SAF004" in ids  # batch before memory_limiter


def test_orphaned_component_is_low():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  otlp/b:
    tls:
      insecure: false
  unused:
processors:
  memory_limiter:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/b]
""")
    assert "COR004" in _ids(lint(cfg))


def test_deprecated_component_flagged():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  logging:
processors:
  memory_limiter:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [logging]
""")
    assert "CUR001" in _ids(lint(cfg))


def test_grade_is_deterministic():
    cfg = parse_config("service:\n  pipelines:\n    traces:\n      receivers: [otlp]\n      exporters: [ghost]\n")
    assert lint(cfg).to_dict() == lint(cfg).to_dict()


CONNECTED = """
receivers:
  otlp:
processors:
  memory_limiter:
connectors:
  spanmetrics:
exporters:
  otlp/b:
    tls: {insecure: false}
    sending_queue: {batch: {}}
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [spanmetrics, otlp/b]
    metrics:
      receivers: [spanmetrics]
      processors: [memory_limiter]
      exporters: [otlp/b]
"""


def test_connectors_are_not_undefined_references():
    ids = {f.rule_id for f in lint(parse_config(CONNECTED)).findings}
    assert "COR001" not in ids


def test_exporter_side_batching_satisfies_the_batch_rule():
    ids = {f.rule_id for f in lint(parse_config(CONNECTED)).findings}
    assert "SAF003" not in ids
