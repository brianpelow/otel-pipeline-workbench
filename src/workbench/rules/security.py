"""Security rules: transport safety and exposure."""

from __future__ import annotations

from workbench.model import CollectorConfig
from workbench.rules.base import Finding, Severity


def _exporter_is_network(comp_type: str) -> bool:
    """Exporters that send over the network and thus need TLS. debug/logging
    exporters write locally and are exempt."""
    return comp_type in ("otlp", "otlp_grpc", "otlphttp", "otlp_http", "loadbalancing", "kafka")


def rule_insecure_tls(config: CollectorConfig) -> list[Finding]:
    """A network exporter with tls.insecure: true sends telemetry unencrypted."""
    out = []
    for raw, comp in config.exporters.items():
        if not _exporter_is_network(comp.id.type):
            continue
        tls = comp.settings.get("tls", {}) or {}
        if tls.get("insecure") is True:
            sev = Severity.CRITICAL if config.is_prod else Severity.HIGH
            out.append(Finding(
                rule_id="SEC001", severity=sev,
                title="Exporter transmits without TLS",
                detail=f"Exporter '{raw}' sets tls.insecure: true, sending telemetry "
                       f"unencrypted over the network.",
                location=raw,
                remediation="Set tls.insecure: false and configure cert_file/key_file, "
                            "or use a secure endpoint.",
            ))
    return out


def rule_missing_tls_block(config: CollectorConfig) -> list[Finding]:
    """A network exporter in prod with no tls block at all is risky -- defaults
    vary and intent is unclear."""
    out = []
    if not config.is_prod:
        return out
    for raw, comp in config.exporters.items():
        if not _exporter_is_network(comp.id.type):
            continue
        if "tls" not in comp.settings:
            out.append(Finding(
                rule_id="SEC002", severity=Severity.MEDIUM,
                title="Network exporter has no explicit TLS configuration",
                detail=f"In a prod config, exporter '{raw}' declares no tls block, "
                       f"leaving transport security to defaults.",
                location=raw,
                remediation="Add an explicit tls block with insecure: false.",
            ))
    return out


SECURITY_RULES = [
    rule_insecure_tls,
    rule_missing_tls_block,
]