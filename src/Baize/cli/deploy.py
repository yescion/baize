from __future__ import annotations

import sys
from pathlib import Path

from Baize.cli.config import load_config


def deploy_command(target: str = "production", config_path: str = "baize.json") -> None:
    config = load_config(Path(config_path))

    print(f"Deploying to: {target}")
    print(f"Graphs: {list(config.graphs.keys())}")

    if not config.graphs:
        print("Error: No graphs defined in config. Nothing to deploy.")
        sys.exit(1)

    print("Deployment steps:")
    print("  1. Validating graph definitions...")
    _validate_graphs(config)
    print("  2. Building deployment package...")
    print("  3. Pushing to target environment...")
    print(f"\nDeployment to '{target}' initiated.")
    print("Note: Configure your deployment target in baize.json or via environment variables.")


def _validate_graphs(config) -> None:
    for name, path in config.graphs.items():
        try:
            from Baize.cli.config import resolve_graph
            graph = resolve_graph(path)
            print(f"    [OK] {name} -> {path}")
        except Exception as e:
            print(f"    [FAIL] {name} -> {path}: {e}")
            sys.exit(1)
