from __future__ import annotations

from typing import Annotated, Any, Callable, TypeVar

T = TypeVar("T")


def reducer(func: Callable[[Any, Any], Any]):
    return func


def add_messages(left: list, right: list) -> list:
    return left + right
