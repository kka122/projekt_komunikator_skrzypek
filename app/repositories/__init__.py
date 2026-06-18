"""Repository layer — the only place that knows SQL.

Each repository wraps one aggregate and exposes intention-revealing methods to the
services. All queries are parameterized (``%s`` placeholders), never f-strings.
"""
from __future__ import annotations

from enum import Enum
from typing import Any


def as_value(x: Any) -> Any:
    """Coerce an Enum member to its primitive value for use as a SQL parameter."""
    return x.value if isinstance(x, Enum) else x
