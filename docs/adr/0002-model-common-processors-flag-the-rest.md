# 0002. Model common processors deeply; flag the rest rather than fake them

**Status:** Accepted

## Context

The Collector has a large and growing set of processors. Modeling all of them faithfully is impractical and would age badly. But a simulator that silently treats an unmodeled processor as a no-op would lie: it would report a retention number that ignores a processor that might drop half the data.

## Decision

The simulator models the common, high-impact cases: tail_sampling policies (status_code, latency, probabilistic, always_sample), attributes actions with literal values, batch and memory_limiter. Any processor, policy or action it does not model is passed through unchanged and explicitly flagged as un-simulated in the output, both per-pipeline and in the effect list.

## Consequences

**Gained:** The retention numbers are honest for configs built from the common processors, which is most of them. When an unmodeled processor is present, the user is told the simulation does not account for it, so they can weigh the result correctly rather than trust a wrong number.

**Accepted:** Coverage is a known, named limit rather than a hidden one. Adding a processor model is a clean, testable contribution. This is the same discipline as the chaos engine naming its blind spot instead of hiding it.
