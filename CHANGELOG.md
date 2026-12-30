# Changelog

## 2026-12-30

### Fixed
- **The simulator invented results for real Collector configs.** It ignored `policies`, `actions` and OTTL, and used defaults of its own. It now reads tail sampling policies and attribute actions, and reports anything else as not simulated.
- Connectors were reported as undefined components, a critical finding.
- The batch rule accepts batching in the exporter's sending queue.

### Changed
- The `tail-sampling.yaml` example uses the Collector's own syntax.

### Security
- GitHub Actions are pinned to commit hashes, and workflows run with read-only tokens unless a job needs more.
- The dependency lock file is committed, checked in CI and refreshed.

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
