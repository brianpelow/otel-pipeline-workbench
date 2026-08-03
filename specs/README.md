# Runnable specs

Real OpenTelemetry Collector configs, committed so the workbench's claims can be
verified by running it against them.

| File | What it demonstrates |
|------|----------------------|
| `clean.yaml` | A well-formed config: memory_limiter first, batch, TLS on, tail sampling. Grades well. |
| `flawed-prod.yaml` | A prod config with insecure TLS, no memory_limiter, and an orphaned exporter. The linter grades it F. |
| `tail-sampling.yaml` | A tail-sampling pipeline the simulator runs telemetry through. |

Run everything:

```bash
uv run python specs/demo.py
```

Or use the CLI directly:

```bash
uv run workbench lint specs/flawed-prod.yaml --fail-on high
uv run workbench simulate specs/tail-sampling.yaml --count 100
```