from __future__ import annotations

from contextvars import ContextVar
from typing import Any, Callable

from Baize.errors import GraphNestingError
from Baize.subgraph.validation import check_nesting_depth, _nesting_depth


class SubgraphWrapper:
    def __init__(
        self,
        compiled,
        *,
        input_mapper: Callable[[dict], dict] | None = None,
        output_mapper: Callable[[dict], dict] | None = None,
        max_depth: int = 5,
    ) -> None:
        self._compiled = compiled
        self._input_mapper = input_mapper
        self._output_mapper = output_mapper
        self._max_depth = max_depth

    def __call__(self, state: dict) -> dict:
        check_nesting_depth(self._max_depth)

        token = _nesting_depth.set(_nesting_depth.get(0) + 1)
        try:
            sub_input = self._input_mapper(state) if self._input_mapper else state
            result = self._compiled.invoke(sub_input)
            return self._output_mapper(result) if self._output_mapper else result
        finally:
            _nesting_depth.reset(token)

    async def __acall__(self, state: dict) -> dict:
        check_nesting_depth(self._max_depth)

        token = _nesting_depth.set(_nesting_depth.get(0) + 1)
        try:
            sub_input = self._input_mapper(state) if self._input_mapper else state
            result = await self._compiled.ainvoke(sub_input)
            return self._output_mapper(result) if self._output_mapper else result
        finally:
            _nesting_depth.reset(token)
