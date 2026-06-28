from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Any

from Baize.checkpoint.types import Checkpoint


class BaseCheckpointSaver(ABC):
    @abstractmethod
    def get(self, config: dict) -> Checkpoint | None:
        ...

    @abstractmethod
    def put(self, config: dict, checkpoint: Checkpoint) -> None:
        ...

    @abstractmethod
    def list(
        self, config: dict, *, limit: int | None = None, before: str | None = None
    ) -> Iterator[Checkpoint]:
        ...

    async def aget(self, config: dict) -> Checkpoint | None:
        return await asyncio.to_thread(self.get, config)

    async def aput(self, config: dict, checkpoint: Checkpoint) -> None:
        await asyncio.to_thread(self.put, config, checkpoint)

    async def alist(
        self, config: dict, *, limit: int | None = None, before: str | None = None
    ) -> list[Checkpoint]:
        return list(await asyncio.to_thread(self.list, config, limit=limit, before=before))
