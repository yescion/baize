import pytest

from Baize.checkpoint.memory import InMemorySaver
from Baize.checkpoint.types import Checkpoint, CheckpointMetadata


class TestInMemorySaver:
    def _make_checkpoint(self, id: str, thread_id: str, **kwargs) -> Checkpoint:
        return Checkpoint(
            id=id,
            thread_id=thread_id,
            parent_id=kwargs.get("parent_id"),
            state=kwargs.get("state", {"value": 0}),
            node=kwargs.get("node", "test"),
            metadata=CheckpointMetadata(),
        )

    def test_put_and_get(self):
        saver = InMemorySaver()
        config = {"configurable": {"thread_id": "t1"}}
        cp = self._make_checkpoint("cp-1", "t1", state={"value": 42})

        saver.put(config, cp)
        result = saver.get(config)
        assert result is not None
        assert result.id == "cp-1"
        assert result.state["value"] == 42

    def test_get_empty(self):
        saver = InMemorySaver()
        result = saver.get({"configurable": {"thread_id": "empty"}})
        assert result is None

    def test_thread_isolation(self):
        saver = InMemorySaver()
        cp1 = self._make_checkpoint("cp-1", "t1", state={"value": 1})
        cp2 = self._make_checkpoint("cp-2", "t2", state={"value": 2})

        saver.put({"configurable": {"thread_id": "t1"}}, cp1)
        saver.put({"configurable": {"thread_id": "t2"}}, cp2)

        r1 = saver.get({"configurable": {"thread_id": "t1"}})
        r2 = saver.get({"configurable": {"thread_id": "t2"}})
        assert r1.state["value"] == 1
        assert r2.state["value"] == 2

    def test_get_latest(self):
        saver = InMemorySaver()
        config = {"configurable": {"thread_id": "t1"}}

        saver.put(config, self._make_checkpoint("cp-1", "t1", state={"value": 1}))
        saver.put(config, self._make_checkpoint("cp-2", "t1", state={"value": 2}))

        result = saver.get(config)
        assert result.id == "cp-2"

    def test_get_by_id(self):
        saver = InMemorySaver()
        config = {"configurable": {"thread_id": "t1"}}

        saver.put(config, self._make_checkpoint("cp-1", "t1", state={"value": 1}))
        saver.put(config, self._make_checkpoint("cp-2", "t1", state={"value": 2}))

        result = saver.get({"configurable": {"thread_id": "t1", "checkpoint_id": "cp-1"}})
        assert result.id == "cp-1"
        assert result.state["value"] == 1

    def test_list_checkpoints(self):
        saver = InMemorySaver()
        config = {"configurable": {"thread_id": "t1"}}

        saver.put(config, self._make_checkpoint("cp-1", "t1"))
        saver.put(config, self._make_checkpoint("cp-2", "t1"))
        saver.put(config, self._make_checkpoint("cp-3", "t1"))

        results = list(saver.list(config))
        assert len(results) == 3
        assert results[0].id == "cp-3"

    def test_list_with_limit(self):
        saver = InMemorySaver()
        config = {"configurable": {"thread_id": "t1"}}

        for i in range(5):
            saver.put(config, self._make_checkpoint(f"cp-{i}", "t1"))

        results = list(saver.list(config, limit=2))
        assert len(results) == 2
