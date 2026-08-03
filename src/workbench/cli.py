"""The workbench CLI: `lint` and `simulate` over a Collector config.

Both subcommands share the parser and model. `lint` grades a config and can gate
CI with --fail-on. `simulate` (added in a later batch) runs telemetry through the
config's pipelines.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from workbench.fixtures import sample_batch
from workbench.linter import lint
from workbench.parser import ConfigParseError, parse_config
from workbench.report import render_lint_text, render_sim_text
from workbench.rules.base import Severity
from workbench.simulator import simulate

_SEV_RANK = {s.value: s.rank for s in Severity}


def _load(path: str):
    text = Path(path).read_text(encoding="utf-8")
    return parse_config(text)


def _cmd_lint(args) -> int:
    try:
        config = _load(args.config)
    except (OSError, ConfigParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    report = lint(config)

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(render_lint_text(report, Path(args.config).name))

    # Gating: fail if any finding is at or above the --fail-on threshold.
    if args.fail_on:
        threshold = _SEV_RANK[args.fail_on]
        worst = max((f.severity.rank for f in report.findings), default=0)
        if worst >= threshold:
            return 2
    return 0


def _cmd_simulate(args) -> int:
    try:
        config = _load(args.config)
    except (OSError, ConfigParseError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    batch = sample_batch(args.count)
    result = simulate(config, batch)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(render_sim_text(result, Path(args.config).name))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="workbench",
        description="Lint and simulate OpenTelemetry Collector configs.",
    )
    sub = parser.add_subparsers(dest="command")

    lint_p = sub.add_parser("lint", help="Lint a Collector config and grade it.")
    lint_p.add_argument("config", help="Path to the Collector YAML config.")
    lint_p.add_argument("--json", action="store_true", help="Emit JSON.")
    lint_p.add_argument("--fail-on", choices=["critical", "high", "medium", "low"],
                        help="Exit non-zero if any finding is at or above this severity.")

    sim_p = sub.add_parser("simulate", help="Run sample telemetry through a config's pipelines.")
    sim_p.add_argument("config", help="Path to the Collector YAML config.")
    sim_p.add_argument("--count", type=int, default=100, help="Number of sample traces.")
    sim_p.add_argument("--json", action="store_true", help="Emit JSON.")

    args = parser.parse_args()
    if args.command == "lint":
        return _cmd_lint(args)
    if args.command == "simulate":
        return _cmd_simulate(args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())