"""Pathway PR status dashboard plugin.

No agent hooks; dashboard files live under ./dashboard.
"""
from __future__ import annotations


def register(*_args, **_kwargs) -> None:
    """Hermes plugin entrypoint. Dashboard-only, no runtime hooks."""
    return None
