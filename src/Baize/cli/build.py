from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from Baize.cli.config import load_config


def build_command(tag: str = "baize-app:latest", config_path: str = "baize.json") -> None:
    config = load_config(Path(config_path))

    dockerfile = Path("Dockerfile")
    if not dockerfile.exists():
        print("No Dockerfile found. Generating one...")
        _generate_dockerfile(config)

    print(f"Building Docker image: {tag}")
    cmd = ["docker", "build", "-t", tag, "."]

    try:
        result = subprocess.run(cmd, check=True, capture_output=False)
        print(f"Successfully built image: {tag}")
    except FileNotFoundError:
        print("Error: Docker not found. Please install Docker first.")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"Error building image: {e}")
        sys.exit(1)


def _generate_dockerfile(config) -> None:
    dockerfile_content = """FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml .
COPY src/ src/

RUN pip install --no-cache-dir .

COPY . .

EXPOSE 8000

CMD ["python", "-m", "Baize.cli.main", "dev", "--host", "0.0.0.0", "--port", "8000", "--no-reload"]
"""
    Path("Dockerfile").write_text(dockerfile_content)
    print("Generated Dockerfile")
