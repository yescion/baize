from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from Baize.cli.config import load_config


def up_command(recreate: bool = False, config_path: str = "baize.json") -> None:
    config = load_config(Path(config_path))

    compose_file = Path("docker-compose.yml")
    if not compose_file.exists():
        print("No docker-compose.yml found. Generating one...")
        _generate_compose(config)

    cmd = ["docker", "compose", "up", "-d"]
    if recreate:
        cmd.append("--force-recreate")
        cmd.append("--build")

    print("Starting production-like environment...")
    try:
        subprocess.run(cmd, check=True)
        print("Environment is up and running!")
        print(f"Access the API at http://localhost:{config.port}")
    except FileNotFoundError:
        print("Error: Docker not found. Please install Docker first.")
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"Error starting environment: {e}")
        sys.exit(1)


def _generate_compose(config) -> None:
    compose_content = f"""version: '3.8'

services:
  baize:
    build: .
    ports:
      - "{config.port}:8000"
    environment:
"""
    for key, value in config.env.items():
        compose_content += f"      - {key}={value}\n"

    compose_content += """    restart: unless-stopped
"""
    Path("docker-compose.yml").write_text(compose_content)
    print("Generated docker-compose.yml")
