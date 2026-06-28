from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.checkpoint.types import Checkpoint, CheckpointMetadata


class DynamoDBSaver(BaseCheckpointSaver):
    def __init__(self, table_name: str = "baize_checkpoints", region: str | None = None) -> None:
        try:
            import boto3
        except ImportError:
            raise ImportError(
                "boto3 is required for DynamoDB support. "
                "Install with: pip install baize-graph[dynamodb]"
            )

        session_kwargs = {}
        if region:
            session_kwargs["region_name"] = region

        self._dynamodb = boto3.resource("dynamodb", **session_kwargs)
        self._table_name = table_name
        self._table = self._dynamodb.Table(table_name)

    @classmethod
    def from_table(cls, table_name: str, region: str | None = None) -> DynamoDBSaver:
        return cls(table_name=table_name, region=region)

    def get(self, config: dict) -> Checkpoint | None:
        thread_id = config.get("configurable", {}).get("thread_id", "default")
        checkpoint_id = config.get("configurable", {}).get("checkpoint_id")

        if checkpoint_id:
            response = self._table.get_item(
                Key={"thread_id": thread_id, "id": checkpoint_id}
            )
            item = response.get("Item")
            if item:
                return self._item_to_checkpoint(item)
            return None

        response = self._table.query(
            KeyConditionExpression="thread_id = :tid",
            ExpressionAttributeValues={":tid": thread_id},
            ScanIndexForward=False,
            Limit=1,
        )

        items = response.get("Items", [])
        if items:
            return self._item_to_checkpoint(items[0])
        return None

    def put(self, config: dict, checkpoint: Checkpoint) -> None:
        item: dict[str, Any] = {
            "thread_id": checkpoint.thread_id,
            "id": checkpoint.id,
            "parent_id": checkpoint.parent_id or "",
            "state": json.dumps(checkpoint.state),
            "node": checkpoint.node,
            "metadata": json.dumps({
                "source": checkpoint.metadata.source,
                "step": checkpoint.metadata.step,
                "writes": checkpoint.metadata.writes,
            }),
            "created_at": checkpoint.created_at.isoformat(),
        }

        if checkpoint.interrupted_node:
            item["interrupted_node"] = checkpoint.interrupted_node
        if checkpoint.interrupt_value is not None:
            item["interrupt_value"] = json.dumps(checkpoint.interrupt_value)

        self._table.put_item(Item=item)

    def list(
        self, config: dict, *, limit: int | None = None, before: str | None = None
    ) -> Iterator[Checkpoint]:
        thread_id = config.get("configurable", {}).get("thread_id", "default")

        kwargs: dict[str, Any] = {
            "KeyConditionExpression": "thread_id = :tid",
            "ExpressionAttributeValues": {":tid": thread_id},
            "ScanIndexForward": False,
        }

        if limit:
            kwargs["Limit"] = limit

        response = self._table.query(**kwargs)
        items = response.get("Items", [])

        found_before = before is None
        for item in items:
            if not found_before:
                if item["id"] == before:
                    found_before = True
                continue
            yield self._item_to_checkpoint(item)

    def _item_to_checkpoint(self, item: dict) -> Checkpoint:
        from datetime import datetime, timezone

        state = json.loads(item["state"]) if isinstance(item["state"], str) else item["state"]
        meta_raw = json.loads(item["metadata"]) if isinstance(item["metadata"], str) else item["metadata"]

        interrupt_value = None
        if "interrupt_value" in item:
            interrupt_value = json.loads(item["interrupt_value"]) if isinstance(item["interrupt_value"], str) else item["interrupt_value"]

        created_at_str = item.get("created_at", "")
        if created_at_str:
            created_at = datetime.fromisoformat(created_at_str)
        else:
            created_at = datetime.now(timezone.utc)

        return Checkpoint(
            id=item["id"],
            thread_id=item["thread_id"],
            parent_id=item.get("parent_id") or None,
            state=state,
            node=item["node"],
            metadata=CheckpointMetadata(
                source=meta_raw.get("source", "loop"),
                step=meta_raw.get("step", 0),
                writes=meta_raw.get("writes", {}),
            ),
            created_at=created_at,
            interrupted_node=item.get("interrupted_node"),
            interrupt_value=interrupt_value,
        )
