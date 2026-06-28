from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, get_type_hints

from Baize.state.reducer import get_reducer


@dataclass
class FieldInfo:
    name: str
    type_: Any
    reducer: Callable | None = None
    default: Any = field(default=None)
    has_default: bool = False


def extract_schema_info(schema: type) -> dict[str, FieldInfo]:
    hints = get_type_hints(schema, include_extras=True)
    fields: dict[str, FieldInfo] = {}

    for name, annotation in hints.items():
        reducer_fn = get_reducer(annotation)
        default = _get_default(schema, name)
        has_default = default is not _NO_DEFAULT

        fields[name] = FieldInfo(
            name=name,
            type_=annotation,
            reducer=reducer_fn,
            default=default if has_default else None,
            has_default=has_default,
        )

    return fields


def initialize_state(schema: type, input_data: dict) -> dict:
    fields = extract_schema_info(schema)
    state: dict[str, Any] = {}

    for name, info in fields.items():
        if name in input_data:
            state[name] = input_data[name]
        elif info.has_default:
            default = info.default
            if isinstance(default, (list, dict, set)):
                state[name] = type(default)()
            else:
                state[name] = default
        elif info.reducer is not None:
            state[name] = _default_for_reducer(info.reducer)

    return state


_NO_DEFAULT = object()


def _get_default(schema: type, field_name: str) -> Any:
    if _is_pydantic(schema):
        model_fields = schema.model_fields
        if field_name in model_fields:
            f = model_fields[field_name]
            if f.default is not None:
                return f.default
            if f.default_factory is not None:
                return f.default_factory()
        return _NO_DEFAULT

    if hasattr(schema, "__annotations__"):
        if hasattr(schema, field_name):
            return getattr(schema, field_name)
        total = getattr(schema, "__total__", True)
        if not total:
            return None
    return _NO_DEFAULT


def _is_pydantic(schema: type) -> bool:
    try:
        from pydantic import BaseModel
        return isinstance(schema, type) and issubclass(schema, BaseModel)
    except ImportError:
        return False


def _default_for_reducer(reducer: Callable) -> Any:
    import operator
    if reducer is operator.add:
        return []
    return None
