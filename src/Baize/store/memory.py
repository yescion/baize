from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from Baize.store.base import BaseStore
from Baize.store.types import StoreItem


class InMemoryStore(BaseStore):
    def __init__(self) -> None:
        self._data: dict[tuple[str, ...], dict[str, StoreItem]] = {}

    def get(self, namespace: tuple[str, ...], key: str) -> StoreItem | None:
        ns_data = self._data.get(namespace)
        if ns_data is None:
            return None
        return ns_data.get(key)

    def put(self, namespace: tuple[str, ...], key: str, value: dict) -> None:
        if namespace not in self._data:
            self._data[namespace] = {}

        existing = self._data[namespace].get(key)
        now = datetime.now(timezone.utc)

        if existing:
            existing.value = value
            existing.updated_at = now
        else:
            self._data[namespace][key] = StoreItem(
                namespace=namespace,
                key=key,
                value=value,
                created_at=now,
                updated_at=now,
            )

    def delete(self, namespace: tuple[str, ...], key: str) -> None:
        ns_data = self._data.get(namespace)
        if ns_data and key in ns_data:
            del ns_data[key]

    def search(
        self,
        namespace: tuple[str, ...],
        *,
        filter: dict | None = None,
        limit: int = 10,
    ) -> list[StoreItem]:
        ns_data = self._data.get(namespace)
        if not ns_data:
            return []

        items = list(ns_data.values())

        if filter:
            filtered = []
            for item in items:
                match = all(
                    item.value.get(k) == v for k, v in filter.items()
                )
                if match:
                    filtered.append(item)
            items = filtered

        return items[:limit]
