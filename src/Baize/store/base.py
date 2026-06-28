from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from Baize.store.types import StoreItem


class BaseStore(ABC):
    @abstractmethod
    def get(self, namespace: tuple[str, ...], key: str) -> StoreItem | None:
        ...

    @abstractmethod
    def put(self, namespace: tuple[str, ...], key: str, value: dict) -> None:
        ...

    @abstractmethod
    def delete(self, namespace: tuple[str, ...], key: str) -> None:
        ...

    @abstractmethod
    def search(
        self,
        namespace: tuple[str, ...],
        *,
        filter: dict | None = None,
        limit: int = 10,
    ) -> list[StoreItem]:
        ...

    async def aget(self, namespace: tuple[str, ...], key: str) -> StoreItem | None:
        return await asyncio.to_thread(self.get, namespace, key)

    async def aput(self, namespace: tuple[str, ...], key: str, value: dict) -> None:
        await asyncio.to_thread(self.put, namespace, key, value)

    async def adelete(self, namespace: tuple[str, ...], key: str) -> None:
        await asyncio.to_thread(self.delete, namespace, key)

    async def asearch(
        self,
        namespace: tuple[str, ...],
        *,
        filter: dict | None = None,
        limit: int = 10,
    ) -> list[StoreItem]:
        return await asyncio.to_thread(
            self.search, namespace, filter=filter, limit=limit
        )
