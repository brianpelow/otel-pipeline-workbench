# 0001. Both tools are deterministic; no LLM

**Status:** Accepted

## Context

A config linter and a telemetry simulator could plausibly use an LLM -- "does this config look risky," "roughly what would this do." That would make both tools' output non-reproducible and unciteable, and would let a probabilistic model invent or miss a finding.

## Decision

Every rule is a pure function from the parsed config to findings. Every processor effect is a pure function from settings and items to a result. The simulator samples using a stable hash of item ids, not per-process randomness. Same input, same output, always.

## Consequences

**Gained:** The linter is CI-gateable -- a grade or a finding is reproducible and can gate a merge. The simulator is usable as a regression check: change a config, re-run, and any change in retention is caused by the config, not by run-to-run noise.

**Accepted:** The tools only know what their rules and processor models encode. Extending them means adding inspectable rules and models, not prompting. That is the correct trade for a tool whose value is trustworthy, explainable output.
