# Security Policy

## Reporting

Open a [security advisory](https://github.com/brianpelow/otel-pipeline-workbench/security/advisories/new) rather than a public issue.

## Scope

This tool reads Collector config files and runs synthetic telemetry through an in-memory model. It makes no network calls, reads no credentials, and never connects to a real Collector or backend. It analyzes configuration; it does not execute it.
