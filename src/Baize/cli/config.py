from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class BaizeConfig:
    dependencies: list[str] = field(default_factory=lambda: ["."])
    graphs: dict[str, str] = field(default_factory=dict)
    env: dict[str, str] = field(default_factory=dict)
    port: int = 8000
    host: str = "0.0.0.0"


def load_config(path: Path | None = None) -> BaizeConfig:
    if path is None:
        path = Path.cwd() / "baize.json"

    if not path.exists():
        return BaizeConfig()

    with open(path) as f:
        data = json.load(f)

    return BaizeConfig(
        dependencies=data.get("dependencies", ["."]),
        graphs=data.get("graphs", {}),
        env=data.get("env", {}),
        port=data.get("port", 8000),
        host=data.get("host", "0.0.0.0"),
    )


def resolve_graph(graph_path: str) -> Any:
    module_path, _, attr_name = graph_path.rpartition(":")
    if not module_path:
        raise ValueError(f"Invalid graph path '{graph_path}'. Expected format: 'module.path:attribute'")

    import importlib
    import sys
    from pathlib import Path

    file_path, _, module_attr = module_path.rpartition("/")
    if file_path:
        sys.path.insert(0, str(Path(file_path).parent))
        module_name = Path(file_path).stem
    else:
        module_name = module_path.replace("/", ".").replace("\\", ".")
        if module_name.endswith(".py"):
            module_name = module_name[:-3]

    module = importlib.import_module(module_name)
    return getattr(module, attr_name)
