import pytest
from typing import TypedDict, Annotated, List
from operator import add

from Baize.state.reducer import get_reducer, apply_reducer


class TestGetReducer:
    def test_annotated_with_reducer(self):
        annotation = Annotated[List[int], add]
        reducer = get_reducer(annotation)
        assert reducer is add

    def test_no_annotation(self):
        reducer = get_reducer(str)
        assert reducer is None

    def test_annotated_without_callable(self):
        annotation = Annotated[str, "some metadata"]
        reducer = get_reducer(annotation)
        assert reducer is None

    def test_custom_reducer(self):
        def my_reducer(left, right):
            return {**left, **right}

        annotation = Annotated[dict, my_reducer]
        reducer = get_reducer(annotation)
        assert reducer is my_reducer


class TestApplyReducer:
    def test_with_add_reducer(self):
        result = apply_reducer([1, 2], [3, 4], add)
        assert result == [1, 2, 3, 4]

    def test_without_reducer(self):
        result = apply_reducer("old", "new", None)
        assert result == "new"

    def test_custom_reducer(self):
        def merge(left, right):
            return {**left, **right}

        result = apply_reducer({"a": 1}, {"b": 2}, merge)
        assert result == {"a": 1, "b": 2}
