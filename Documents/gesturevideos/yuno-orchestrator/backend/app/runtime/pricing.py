"""Rough per-1k-token USD pricing for cost tracking.
These are approximations — keep them in one place so the UI shows consistent numbers.
"""
from __future__ import annotations

# (input_per_1k, output_per_1k) in USD
_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o": (0.0025, 0.010),
    "gpt-4o-mini": (0.00015, 0.0006),
    "gpt-4.1": (0.002, 0.008),
    "gpt-4.1-mini": (0.0004, 0.0016),
    "claude-3-5-sonnet-latest": (0.003, 0.015),
    "claude-3-5-haiku-latest": (0.0008, 0.004),
    "claude-sonnet-4-5": (0.003, 0.015),
}


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pin, pout = _PRICING.get(model, (0.001, 0.003))  # safe default
    return (prompt_tokens / 1000) * pin + (completion_tokens / 1000) * pout
