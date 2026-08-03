"""Parser: real Collector config shapes, instance naming, error handling."""

from __future__ import annotations

import pytest

from workbench.model import Signal
from workbench.parser import ConfigParseError, parse_config


def test_parses_components_and_pipelines():
    cfg = parse_config("""
receivers:
  otlp:
exporters:
  otlp/backend:
processors:
  batch:
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
""")
    assert "otlp" in cfg.receivers
    assert "otlp/backend" in cfg.exporters
    assert len(cfg.pipelines) == 1
    assert cfg.pipelines[0].signal is Signal.TRACES


def test_instance_naming_preserved():
    cfg = parse_config("exporters:\n  otlp/a:\n  otlp/b:\nservice:\n  pipelines:\n    traces:\n      exporters: [otlp/a]\n")
    assert cfg.exporters["otlp/a"].id.type == "otlp"
    assert cfg.exporters["otlp/a"].id.name == "a"


def test_named_pipeline():
    cfg = parse_config("service:\n  pipelines:\n    traces/2:\n      receivers: [otlp]\n")
    assert cfg.pipelines[0].label == "traces/2"


def test_workbench_tags_read():
    cfg = parse_config("workbench:\n  env: prod\nservice:\n  pipelines:\n    traces:\n      receivers: [otlp]\n")
    assert cfg.is_prod


def test_invalid_yaml_raises():
    with pytest.raises(ConfigParseError):
        parse_config("this: is: not: valid: yaml:")


def test_unknown_signal_raises():
    with pytest.raises(ConfigParseError):
        parse_config("service:\n  pipelines:\n    banana:\n      receivers: [otlp]\n")


def test_profiles_signal_parses():
    cfg = parse_config("service:\n  pipelines:\n    profiles:\n      receivers: [otlp]\n")
    assert cfg.pipelines[0].signal is Signal.PROFILES