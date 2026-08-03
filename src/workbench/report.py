"""Shared rendering helpers for lint and simulate output (text + JSON)."""

from __future__ import annotations

from workbench.linter import LintReport


def render_lint_text(report: LintReport, config_name: str) -> str:
    lines = [
        "=" * 68,
        f"  LINT REPORT: {config_name}",
        "=" * 68,
        f"  Grade: {report.grade}    Findings: {report.total_findings}",
        f"  {report.by_severity}",
        "",
    ]
    if not report.findings:
        lines.append("  No findings. Config is clean.")
    for f in report.findings:
        lines.append(f"  [{f.severity.value.upper():8}] {f.rule_id}  {f.title}")
        lines.append(f"             where: {f.location}")
        lines.append(f"             {f.detail}")
        lines.append(f"             fix:   {f.remediation}")
        lines.append("")
    return "\n".join(lines)

def render_sim_text(result, config_name: str) -> str:
    d = result.to_dict()
    lines = [
        "=" * 68,
        f"  SIMULATION: {config_name}",
        "=" * 68,
        (
            f"  {d['total_items_in']} items in -> {d['total_items_out']} out  "
            f"({d['overall_retention_pct']}% retained, {d['total_dropped']} dropped)"
        ),
        "",
    ]
    for p in d["pipelines"]:
        lines.append(f"  Pipeline {p['pipeline']} [{p['signal']}]: "
                     f"{p['items_in']} -> {p['items_out']} ({p['retention_pct']}%)")
        for e in p["effects"]:
            flag = "" if e["modeled"] else "  [NOT MODELED]"
            lines.append(f"    {e['processor']:16} {e['in']:4} -> {e['out']:4}  {e['note']}{flag}")
        if p["unmodeled_processors"]:
            lines.append(f"    note: un-modeled processors passed through: "
                         f"{', '.join(p['unmodeled_processors'])}")
        lines.append("")
    return "\n".join(lines)
