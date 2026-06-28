from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from Baize.types import interrupt


@dataclass
class GraphInterruptResult:
    value: Any
    node: str | None = None
    state: dict | None = None
