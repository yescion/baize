from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from Baize.constants import _SENTINEL
from Baize.errors import GraphInterrupt

_resume_value: ContextVar[Any] = ContextVar("_resume_value", default=_SENTINEL)


def interrupt(value: Any) -> Any:
    resume = _resume_value.get(_SENTINEL)
    if resume is not _SENTINEL:
        return resume
    raise GraphInterrupt(value)


@dataclass
class Command:
    resume: Any = None
    goto: str | None = None


@dataclass
class Send:
    node: str
    arg: Any = None
