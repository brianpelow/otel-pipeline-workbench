# Contributing

## Setup

```bash
uv sync --all-extras
uv run pytest
uv run ruff check src tests
```

## Invariants

1. **Deterministic.** Rules and processor models are pure functions. The simulator uses a stable hash, never per-run randomness. See ADR 0001.
2. **Honest coverage.** A processor the simulator does not model is passed through and flagged, never silently treated as a no-op. See ADR 0002.
3. **No network in tests.** Everything runs on in-memory configs and fixtures.

## Adding a linter rule

Add a pure function to the right pack in `src/workbench/rules/`, return `Finding`s with a stable rule id, and register it in the pack's list. Add a test that a config with the defect produces the finding and a clean config does not.

## Adding a processor model

Add a function to `src/workbench/processors.py` and register it in `MODELED`. It must be a pure function of settings and items. Add a test.
