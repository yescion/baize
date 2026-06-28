import pytest

from Baize.store.memory import InMemoryStore


class TestInMemoryStore:
    def test_put_and_get(self):
        store = InMemoryStore()
        store.put(("user", "123"), "prefs", {"theme": "dark"})

        item = store.get(("user", "123"), "prefs")
        assert item is not None
        assert item.value == {"theme": "dark"}

    def test_get_nonexistent(self):
        store = InMemoryStore()
        item = store.get(("user", "123"), "missing")
        assert item is None

    def test_update_existing(self):
        store = InMemoryStore()
        store.put(("ns",), "key", {"v": 1})
        store.put(("ns",), "key", {"v": 2})

        item = store.get(("ns",), "key")
        assert item.value == {"v": 2}

    def test_delete(self):
        store = InMemoryStore()
        store.put(("ns",), "key", {"v": 1})
        store.delete(("ns",), "key")

        item = store.get(("ns",), "key")
        assert item is None

    def test_search(self):
        store = InMemoryStore()
        store.put(("users",), "u1", {"name": "Alice", "role": "admin"})
        store.put(("users",), "u2", {"name": "Bob", "role": "user"})
        store.put(("users",), "u3", {"name": "Charlie", "role": "admin"})

        results = store.search(("users",), filter={"role": "admin"})
        assert len(results) == 2

    def test_search_with_limit(self):
        store = InMemoryStore()
        for i in range(10):
            store.put(("items",), f"item-{i}", {"index": i})

        results = store.search(("items",), limit=3)
        assert len(results) == 3

    def test_namespace_isolation(self):
        store = InMemoryStore()
        store.put(("ns1",), "key", {"v": 1})
        store.put(("ns2",), "key", {"v": 2})

        item1 = store.get(("ns1",), "key")
        item2 = store.get(("ns2",), "key")
        assert item1.value == {"v": 1}
        assert item2.value == {"v": 2}
