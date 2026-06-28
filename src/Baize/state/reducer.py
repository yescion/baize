from __future__ import annotations

from typing import Any, Callable, get_args, get_origin, Annotated


def get_reducer(annotation: Any) -> Callable | None:
    if get_origin(annotation) is Annotated:
        args = get_args(annotation)
        for meta in args[1:]:
            if callable(meta):
                return meta
    return None


def apply_reducer(current_value: Any, update_value: Any, reducer: Callable | None) -> Any:
    if reducer is None:
        return update_value
    return reducer(current_value, update_value)
