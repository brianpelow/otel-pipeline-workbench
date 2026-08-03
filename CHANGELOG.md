# Changelog

## [0.1.0] - 2026-08-03

### Added
- Collector config model and YAML parser (receivers, processors, exporters, extensions, service.pipelines)
- Pipeline graph builder: orphan detection, undefined-reference detection
- Linter with four rule packs (correctness, security, safety/cost, currency) and letter grading
- `workbench lint` with --fail-on gating for CI
- Deterministic telemetry simulator with modeled processors (filter, tail_sampling, attributes, transform, batch, memory_limiter)
- `workbench simulate` reporting per-pipeline retention and per-processor effects
- Profiles (fourth signal) recognized and modeled
- Three committed spec configs and a runnable demo
- 20 tests, all offline
