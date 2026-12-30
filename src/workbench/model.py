"""The Collector configuration model.

This faithfully represents the structure of a real OpenTelemetry Collector
config: top-level `receivers`, `processors`, `exporters`, `extensions`, and a
`service` block whose `pipelines` wire named components together per signal.

The model is the shared spine both tools sit on. It is intentionally a
structural representation -- it holds the config as declared, without judging
it. The linter judges correctness and safety; the simulator computes effects.
Keeping the model neutral means one parse feeds both tools.

A component is identified by its type and an optional name: `otlp` and
`otlp/2` are two instances of the otlp type. We preserve that distinction
because a config commonly runs two exporters of the same type to different
backends, and the pipeline graph must tell them apart.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Signal(str, Enum):
    """The telemetry signals a pipeline can carry."""

    TRACES = "traces"
    METRICS = "metrics"
    LOGS = "logs"
    PROFILES = "profiles"  # the fourth signal (alpha, 2026); modeled, not deeply simulated


class ComponentKind(str, Enum):
    RECEIVER = "receiver"
    PROCESSOR = "processor"
    EXPORTER = "exporter"
    EXTENSION = "extension"
    CONNECTOR = "connector"


@dataclass(frozen=True)
class ComponentId:
    """A component reference: a type plus an optional instance name.

    `otlp` -> type=otlp, name=None. `otlp/backend2` -> type=otlp, name=backend2.
    The raw string is preserved for reporting.
    """

    type: str
    name: str | None
    raw: str

    @staticmethod
    def parse(raw: str) -> ComponentId:
        raw = raw.strip()
        if "/" in raw:
            t, n = raw.split("/", 1)
            return ComponentId(type=t.strip(), name=n.strip(), raw=raw)
        return ComponentId(type=raw, name=None, raw=raw)

    def __str__(self) -> str:
        return self.raw


@dataclass
class Component:
    """A defined component: its id and its settings block."""

    id: ComponentId
    kind: ComponentKind
    settings: dict = field(default_factory=dict)


@dataclass
class Pipeline:
    """One signal pipeline: an ordered list of component references.

    Order matters for processors -- the Collector runs them in the sequence
    declared, and several linter rules and the entire simulator depend on it.
    """

    signal: Signal
    name: str | None  # pipelines can be named, e.g. traces/2
    receivers: list[ComponentId] = field(default_factory=list)
    processors: list[ComponentId] = field(default_factory=list)
    exporters: list[ComponentId] = field(default_factory=list)

    @property
    def label(self) -> str:
        return f"{self.signal.value}" + (f"/{self.name}" if self.name else "")


@dataclass
class CollectorConfig:
    """A parsed Collector configuration."""

    receivers: dict[str, Component] = field(default_factory=dict)
    processors: dict[str, Component] = field(default_factory=dict)
    exporters: dict[str, Component] = field(default_factory=dict)
    extensions: dict[str, Component] = field(default_factory=dict)
    # A connector is an exporter in one pipeline and a receiver in another.
    connectors: dict[str, Component] = field(default_factory=dict)
    service_extensions: list[ComponentId] = field(default_factory=list)
    pipelines: list[Pipeline] = field(default_factory=list)
    # Free-form tags a user can set to mark environment, e.g. {"env": "prod"}.
    # Some rules are stricter in prod. Read from an optional top-level
    # `workbench:` block that is ignored by the real Collector.
    tags: dict = field(default_factory=dict)

    def defined_ids(self, kind: ComponentKind) -> set[str]:
        table = {
            ComponentKind.RECEIVER: self.receivers,
            ComponentKind.PROCESSOR: self.processors,
            ComponentKind.EXPORTER: self.exporters,
            ComponentKind.EXTENSION: self.extensions,
            ComponentKind.CONNECTOR: self.connectors,
        }[kind]
        return set(table.keys())

    @property
    def is_prod(self) -> bool:
        return str(self.tags.get("env", "")).lower() in ("prod", "production")