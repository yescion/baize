from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class NodeSpec:
    name: str
    action: Callable
    is_async: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        self.is_async = asyncio.iscoroutinefunction(self.action)


@dataclass
class Edge:
    source: str
    target: str


@dataclass
class ConditionalEdge:
    source: str
    path: Callable[[dict], str]
    mapping: dict[str, str] | None = None
