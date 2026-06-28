from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from Baize.state.reducer import apply_reducer


@dataclass
class StateChannel:
    name: str
    value: Any
    reducer: Callable | None = None

    def update(self, new_value: Any) -> None:
        self.value = apply_reducer(self.value, new_value, self.reducer)


class ChannelManager:
    def __init__(self, channels: dict[str, StateChannel]) -> None:
        self._channels = channels

    @classmethod
    def from_state(
        cls, state: dict[str, Any], schema_info: dict
    ) -> ChannelManager:
        channels: dict[str, StateChannel] = {}
        for name, value in state.items():
            reducer = None
            if name in schema_info:
                reducer = schema_info[name].reducer
            channels[name] = StateChannel(name=name, value=value, reducer=reducer)
        return cls(channels)

    def apply_updates(self, updates: dict[str, Any]) -> None:
        for key, value in updates.items():
            if key in self._channels:
                self._channels[key].update(value)
            else:
                self._channels[key] = StateChannel(name=key, value=value)

    def get_state(self) -> dict[str, Any]:
        return {name: ch.value for name, ch in self._channels.items()}

    def get(self, key: str, default: Any = None) -> Any:
        ch = self._channels.get(key)
        if ch is None:
            return default
        return ch.value
