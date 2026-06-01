"""Utility helpers for TokenLens."""

from __future__ import annotations


def format_cost(usd: float) -> str:
    """Format a USD amount: '$0.0012', '$1.50', '$1,234'."""
    if usd == 0:
        return "$0.00"
    if abs(usd) < 0.01:
        return f"${usd:.4f}"
    if abs(usd) >= 1000:
        return f"${usd:,.0f}"
    return f"${usd:.2f}"


def format_monthly_cost(usd: float) -> str:
    """Format as monthly cost string."""
    return f"{format_cost(usd)}/mo"
