from __future__ import annotations

import copy
from collections import defaultdict
from collections.abc import Iterator
from typing import Any

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.checkpoint.types import Checkpoint


class InMemorySaver(BaseCheckpointSaver):
    def __init__(self) -> None:
        self._storage: dict[str, list[Checkpoint]] = defaultdict(list)

    def _thread_id(self, config: dict) -> str:
        return config.get("configurable", {}).get("thread_id", "default")

    def get(self, config: dict) -> Checkpoint | None:
        thread_id = self._thread_id(config)
        checkpoints = self._storage.get(thread_id)
        if not checkpoints:
            return None

        checkpoint_id = config.get("configurable", {}).get("checkpoint_id")
        if checkpoint_id:
            for cp in reversed(checkpoints):
                if cp.id == checkpoint_id:
                    return copy.deepcopy(cp)
            return None

        return copy.deepcopy(checkpoints[-1])

    def put(self, config: dict, checkpoint: Checkpoint) -> None:
        thread_id = self._thread_id(config)
        self._storage[thread_id].append(copy.deepcopy(checkpoint))

    def list(
        self, config: dict, *, limit: int | None = None, before: str | None = None
    ) -> Iterator[Checkpoint]:
        thread_id = self._thread_id(config)
        checkpoints = self._storage.get(thread_id, [])

        result = list(reversed(checkpoints))

        if before:
            filtered = []
            found = False
            for cp in result:
                if found:
                    filtered.append(cp)
                if cp.id == before:
                    found = True
            result = filtered

        if limit:
            result = result[:limit]

        yield from result
