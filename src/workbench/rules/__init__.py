"""Linter rule packs.

Each rule is a pure function from a CollectorConfig to a list of Findings. Rules
are deterministic: the same config always yields the same findings, in a stable
order. No rule depends on network, wall-clock, or an LLM.

Rules are grouped into packs by concern (correctness, security, safety, currency)
so a user can reason about what each category checks. The registry at the bottom
is the full ordered rule set the linter runs.
"""

from __future__ import annotations

from workbench.rules.correctness import CORRECTNESS_RULES
from workbench.rules.currency import CURRENCY_RULES
from workbench.rules.safety import SAFETY_RULES
from workbench.rules.security import SECURITY_RULES

ALL_RULES = CORRECTNESS_RULES + SECURITY_RULES + SAFETY_RULES + CURRENCY_RULES