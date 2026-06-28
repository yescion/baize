from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class CheckpointMetadata:
    source: str = "loop"
    step: int = 0
    writes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Checkpoint:
    id: str
    thread_id: str
    parent_id: str | None
    state: dict[str, Any]
    node: str
    metadata: CheckpointMetadata
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    pending_sends: list[Any] = field(default_factory=list)
    interrupted_node: str | None = None
    interrupt_value: Any = None
