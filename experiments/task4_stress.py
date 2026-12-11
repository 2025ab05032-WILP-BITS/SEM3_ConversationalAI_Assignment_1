"""Deterministic clipping checks for the bounded Task 4 stress case."""

from service_mate.llm import trim_prompt_parts
from service_mate.memory import estimate_tokens


STRESS_POLICIES = ("priority", "oldest", "blind")
PROTECTED = ("saved_preferences", "current_turn", "repair")


def compare_estimated(parts):
    """Compare how estimated token budgets affect protected context under each trimming policy."""
    mandatory = {key: parts[key] for key in PROTECTED}
    estimated_budget = estimate_tokens(mandatory) + 40
    rows = []
    for policy in STRESS_POLICIES:
        kept, dropped = trim_prompt_parts(parts, estimate_tokens, estimated_budget, policy=policy)
        rows.append({
            "policy": policy, "estimated_budget": estimated_budget, "estimated_tokens": estimate_tokens(kept),
            "protected_retained": all(key in kept and kept[key] == value for key, value in mandatory.items()),
            "evictions": {key: len(value) if isinstance(value, list) else value for key, value in dropped.items()},
        })
    return rows
