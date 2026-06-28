from __future__ import annotations

from contextvars import ContextVar

from Baize.errors import GraphNestingError

_nesting_depth: ContextVar[int] = ContextVar("_nesting_depth", default=0)


def check_nesting_depth(max_depth: int = 5) -> None:
    current = _nesting_depth.get(0)
    if current >= max_depth:
        raise GraphNestingError(
            f"Subgraph nesting depth {current} exceeds maximum of {max_depth}"
        )
