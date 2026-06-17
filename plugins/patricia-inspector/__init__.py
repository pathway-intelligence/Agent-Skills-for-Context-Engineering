"""Patricia inspector dashboard plugin.

No agent hooks; dashboard files live under ./dashboard.
"""
from __future__ import annotations


def register(*_args, **_kwargs) -> None:
    """Hermes plugin entrypoint.

    The inspector is dashboard-only, so there are no runtime hooks to attach.
    """
    return None
