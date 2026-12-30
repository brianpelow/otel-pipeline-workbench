# otel-pipeline-workbench

> A deterministic workbench for OpenTelemetry Collector configs. **Lint** them for correctness, security, and cost-safety, and **simulate** telemetry flow to see what a config actually drops, samples, and transforms -- before it reaches production. CI-gateable, no LLM.

![CI](https://github.com/brianpelow/otel-pipeline-workbench/actions/workflows/ci.yml/badge.svg)
![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.11+-green.svg)

## Why this exists

OpenTelemetry graduated CNCF in 2026 and is now the observability standard. The hard part is no longer adopting it -- it is operating the Collector safely at scale. The community's own surveys put configuration management, backward compatibility, and cost control at the top of the pain list, with most teams running many collectors and leaning on tail sampling to keep telemetry bills sane.

This workbench targets exactly that. It does not instrument your code or ship your data. It reasons about your Collector configuration, deterministically, and answers two questions:

- **Is this config correct and safe?** (`workbench lint`)
- **What will this config actually do to my telemetry?** (`workbench simulate`)

## Lint

```bash
uv run workbench lint specs/flawed-prod.yaml --fail-on high
```

The linter builds the pipeline graph and runs rule packs, producing a graded report with named findings, each with a severity, a location, and a concrete fix. It is CI-gateable: `--fail-on high` exits non-zero if any finding is at or above that severity.

| Pack | Checks |
|------|--------|
| Correctness | undefined component references, pipelines missing a receiver/exporter, orphaned components, no pipelines |
| Security | TLS disabled on network exporters (critical in prod), missing TLS block in prod |
| Safety and cost | missing/misordered memory_limiter, no batching (processor or exporter queue), batch before memory_limiter |
| Currency | deprecated/removed components, profiles pipeline (alpha) in prod |

Grading follows the portfolio's security-floor principle: a single critical finding forces an F, because a config that will not start or transmits in the clear is not a B no matter how clean the rest is.

## Simulate

```bash
uv run workbench simulate specs/tail-sampling.yaml --count 100
```

The simulator runs a deterministic sample of telemetry through the config's pipelines, applying each processor's modeled effect in order, and reports what comes out:

This answers the question every platform team has before changing a sampling policy: *what will I lose?* The tail-sampling model reflects the 2026 best practice -- keep 100% of errors and slow traces, sample the happy path. Because the simulation is deterministic (stable hashing, not per-run randomness), you can use it as a regression check: change the config, re-run, and see exactly how retention shifts.

### Honest about coverage

| Processor | What is simulated |
|-----------|-------------------|
| `tail_sampling` | `policies` of type `status_code` (ERROR), `latency`, `probabilistic` and `always_sample` |
| `attributes` | `actions` of type insert, update, upsert and delete with literal values |
| `batch`, `memory_limiter` | Passed through; neither drops data in a run without memory pressure |
| `filter` | Only the workbench shorthand `drop_names`. OTTL conditions are not evaluated |
| `transform` | Not simulated. OTTL statements are not evaluated |

Anything else, including a policy or action type not listed here, is passed through and **flagged as not simulated**. The tool does not guess at an effect it cannot compute.

## Prove it yourself

Three real Collector configs are committed in `specs/`. Run everything:

```bash
uv run python specs/demo.py
```

## The four signals

Traces, metrics, logs, and -- modeled here -- **profiles**, the fourth signal that entered public alpha in 2026. The workbench recognizes profiles pipelines and flags their use in prod as alpha-risk, so the tool is ready for the fourth signal as it matures.

## Design decisions

- [0001](./docs/adr/0001-deterministic-lint-and-simulate.md) -- Both tools are deterministic; no LLM
- [0002](./docs/adr/0002-model-common-processors-flag-the-rest.md) -- Model common processors deeply; flag the rest rather than fake them

## License

Apache 2.0
