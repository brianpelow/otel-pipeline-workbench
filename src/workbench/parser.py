"""Parse real OpenTelemetry Collector YAML into the config model.

This reads the actual Collector config structure -- receivers, processors,
exporters, connectors, extensions, and service.pipelines -- and produces a CollectorConfig.
It is deliberately tolerant of the parts it does not model: unknown component
settings are preserved verbatim in a component's settings dict rather than
rejected, so a real-world config with components we do not deeply understand
still parses and still gets the correctness and security checks that do not
depend on component internals.

An optional top-level `workbench:` block (ignored by the real Collector) can
carry tags like `env: prod` to make environment-sensitive rules stricter. This
keeps the file a valid Collector config while letting the workbench know context.
"""

from __future__ import annotations

import yaml

from workbench.model import (
    CollectorConfig,
    Component,
    ComponentId,
    ComponentKind,
    Pipeline,
    Signal,
)


class ConfigParseError(Exception):
    """Raised when the YAML is not a usable Collector config."""


def _components(section: dict, kind: ComponentKind) -> dict[str, Component]:
    out: dict[str, Component] = {}
    if not section:
        return out
    for raw_id, settings in section.items():
        out[raw_id] = Component(
            id=ComponentId.parse(raw_id),
            kind=kind,
            settings=settings if isinstance(settings, dict) else {},
        )
    return out


def _pipeline_refs(entry: dict, key: str) -> list[ComponentId]:
    vals = (entry or {}).get(key, []) or []
    return [ComponentId.parse(v) for v in vals]


def _parse_pipelines(service: dict) -> list[Pipeline]:
    pipelines: list[Pipeline] = []
    section = service.get("pipelines") or {}
    if not isinstance(section, dict):
        raise ConfigParseError("`service.pipelines` must be a mapping")
    for raw_name, entry in section.items():
        if entry is not None and not isinstance(entry, dict):
            raise ConfigParseError(f"pipeline '{raw_name}' must be a mapping")
        # raw_name is like "traces", "traces/2", "metrics"
        if "/" in raw_name:
            sig_str, name = raw_name.split("/", 1)
        else:
            sig_str, name = raw_name, None
        try:
            signal = Signal(sig_str.strip())
        except ValueError as exc:
            raise ConfigParseError(
                f"pipeline '{raw_name}' names an unknown signal '{sig_str}'"
            ) from exc
        pipelines.append(
            Pipeline(
                signal=signal,
                name=name,
                receivers=_pipeline_refs(entry, "receivers"),
                processors=_pipeline_refs(entry, "processors"),
                exporters=_pipeline_refs(entry, "exporters"),
            )
        )
    return pipelines


def parse_config(text: str) -> CollectorConfig:
    """Parse Collector YAML text into a CollectorConfig."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ConfigParseError(f"invalid YAML: {str(exc)[:120]}") from exc

    if not isinstance(data, dict):
        raise ConfigParseError("top-level config must be a mapping")

    service = data.get("service") or {}
    if not isinstance(service, dict):
        raise ConfigParseError("`service` must be a mapping")

    config = CollectorConfig(
        receivers=_components(data.get("receivers"), ComponentKind.RECEIVER),
        processors=_components(data.get("processors"), ComponentKind.PROCESSOR),
        exporters=_components(data.get("exporters"), ComponentKind.EXPORTER),
        extensions=_components(data.get("extensions"), ComponentKind.EXTENSION),
        connectors=_components(data.get("connectors"), ComponentKind.CONNECTOR),
        service_extensions=[ComponentId.parse(e) for e in (service.get("extensions", []) or [])],
        pipelines=_parse_pipelines(service),
        tags=(data.get("workbench") or {}) if isinstance(data.get("workbench"), dict) else {},
    )
    return config