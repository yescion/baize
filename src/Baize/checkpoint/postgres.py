from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

from Baize.checkpoint.base import BaseCheckpointSaver
from Baize.checkpoint.types import Checkpoint, CheckpointMetadata


class PostgresSaver(BaseCheckpointSaver):
    def __init__(self, conn_string: str) -> None:
        self._conn_string = conn_string
        self._conn = None

    @classmethod
    def from_conn_string(cls, conn_string: str) -> PostgresSaver:
        return cls(conn_string)

    def _ensure_table(self) -> None:
        import psycopg

        if self._conn is None:
            self._conn = psycopg.connect(self._conn_string)

        with self._conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS baize_checkpoints (
                    id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    parent_id TEXT,
                    state JSONB NOT NULL,
                    node TEXT NOT NULL,
                    metadata JSONB NOT NULL,
                    interrupted_node TEXT,
                    interrupt_value JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_baize_cp_thread
                ON baize_checkpoints (thread_id, created_at DESC)
            """)
            self._conn.commit()

    def _get_conn(self):
        import psycopg

        if self._conn is None:
            self._conn = psycopg.connect(self._conn_string)
            self._ensure_table()
        return self._conn

    def get(self, config: dict) -> Checkpoint | None:
        conn = self._get_conn()
        thread_id = config.get("configurable", {}).get("thread_id", "default")
        checkpoint_id = config.get("configurable", {}).get("checkpoint_id")

        with conn.cursor() as cur:
            if checkpoint_id:
                cur.execute(
                    "SELECT * FROM baize_checkpoints WHERE id = %s",
                    (checkpoint_id,),
                )
            else:
                cur.execute(
                    "SELECT * FROM baize_checkpoints WHERE thread_id = %s ORDER BY created_at DESC LIMIT 1",
                    (thread_id,),
                )

            row = cur.fetchone()
            if row is None:
                return None

            return self._row_to_checkpoint(row, cur.description)

    def put(self, config: dict, checkpoint: Checkpoint) -> None:
        conn = self._get_conn()

        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO baize_checkpoints (id, thread_id, parent_id, state, node, metadata, interrupted_node, interrupt_value, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    state = EXCLUDED.state,
                    node = EXCLUDED.node,
                    metadata = EXCLUDED.metadata,
                    interrupted_node = EXCLUDED.interrupted_node,
                    interrupt_value = EXCLUDED.interrupt_value
            """, (
                checkpoint.id,
                checkpoint.thread_id,
                checkpoint.parent_id,
                json.dumps(checkpoint.state),
                checkpoint.node,
                json.dumps({
                    "source": checkpoint.metadata.source,
                    "step": checkpoint.metadata.step,
                    "writes": checkpoint.metadata.writes,
                }),
                checkpoint.interrupted_node,
                json.dumps(checkpoint.interrupt_value) if checkpoint.interrupt_value else None,
                checkpoint.created_at,
            ))
            conn.commit()

    def list(
        self, config: dict, *, limit: int | None = None, before: str | None = None
    ) -> Iterator[Checkpoint]:
        conn = self._get_conn()
        thread_id = config.get("configurable", {}).get("thread_id", "default")

        query = "SELECT * FROM baize_checkpoints WHERE thread_id = %s"
        params: list[Any] = [thread_id]

        if before:
            query += " AND created_at < (SELECT created_at FROM baize_checkpoints WHERE id = %s)"
            params.append(before)

        query += " ORDER BY created_at DESC"

        if limit:
            query += " LIMIT %s"
            params.append(limit)

        with conn.cursor() as cur:
            cur.execute(query, params)
            for row in cur.fetchall():
                yield self._row_to_checkpoint(row, cur.description)

    def _row_to_checkpoint(self, row, description) -> Checkpoint:
        cols = [d[0] for d in description]
        data = dict(zip(cols, row))

        meta_raw = data["metadata"]
        if isinstance(meta_raw, str):
            meta_raw = json.loads(meta_raw)

        state = data["state"]
        if isinstance(state, str):
            state = json.loads(state)

        interrupt_value = data.get("interrupt_value")
        if isinstance(interrupt_value, str):
            interrupt_value = json.loads(interrupt_value)

        return Checkpoint(
            id=data["id"],
            thread_id=data["thread_id"],
            parent_id=data.get("parent_id"),
            state=state,
            node=data["node"],
            metadata=CheckpointMetadata(
                source=meta_raw.get("source", "loop"),
                step=meta_raw.get("step", 0),
                writes=meta_raw.get("writes", {}),
            ),
            created_at=data["created_at"],
            interrupted_node=data.get("interrupted_node"),
            interrupt_value=interrupt_value,
        )

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
