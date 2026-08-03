"""Demo: lint three configs and simulate a sampling pipeline.

Run from the repo root:  uv run python specs/demo.py

Shows the workbench on real Collector configs committed alongside it:
a clean config that grades well, a flawed prod config the linter catches, and
a tail-sampling config the simulator runs telemetry through.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from workbench.fixtures import sample_batch
from workbench.linter import lint
from workbench.parser import parse_config
from workbench.report import render_lint_text, render_sim_text
from workbench.simulator import simulate

SPECS = Path(__file__).parent


def _lint(name: str) -> None:
    cfg = parse_config((SPECS / name).read_text(encoding="utf-8"))
    report = lint(cfg)
    print(f"### {name}: grade {report.grade}, {report.total_findings} finding(s)")
    for f in report.findings:
        print(f"    [{f.severity.value:8}] {f.rule_id} {f.title} ({f.location})")
    print()


def main() -> int:
    print("=== LINT ===\n")
    for name in ("clean.yaml", "flawed-prod.yaml", "tail-sampling.yaml"):
        _lint(name)

    print("=== SIMULATE (tail-sampling.yaml, 100 traces) ===\n")
    cfg = parse_config((SPECS / "tail-sampling.yaml").read_text(encoding="utf-8"))
    result = simulate(cfg, sample_batch(100))
    print(render_sim_text(result, "tail-sampling.yaml"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())