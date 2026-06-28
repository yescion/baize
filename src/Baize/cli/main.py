from __future__ import annotations

try:
    import typer
except ImportError:
    raise ImportError(
        "CLI dependencies not installed. Install with: pip install baize-graph[cli]"
    )

from Baize.cli.dev import dev_command
from Baize.cli.build import build_command
from Baize.cli.up import up_command
from Baize.cli.deploy import deploy_command

app = typer.Typer(
    name="baize",
    help="Baize - State Graph Agent Orchestration Framework CLI",
    add_completion=False,
)


@app.command("dev")
def dev(
    host: str = typer.Option("127.0.0.1", help="Host to bind"),
    port: int = typer.Option(8000, help="Port to bind"),
    reload: bool = typer.Option(True, help="Enable hot reload"),
    config: str = typer.Option("baize.json", help="Path to config file"),
):
    """Start local development server with hot reload."""
    dev_command(host=host, port=port, reload=reload, config_path=config)


@app.command("build")
def build(
    tag: str = typer.Option("baize-app:latest", help="Docker image tag"),
    config: str = typer.Option("baize.json", help="Path to config file"),
):
    """Build production Docker image."""
    build_command(tag=tag, config_path=config)


@app.command("up")
def up(
    recreate: bool = typer.Option(False, help="Force recreate containers"),
    config: str = typer.Option("baize.json", help="Path to config file"),
):
    """Start production-like environment in Docker."""
    up_command(recreate=recreate, config_path=config)


@app.command("deploy")
def deploy(
    target: str = typer.Option("production", help="Deployment target"),
    config: str = typer.Option("baize.json", help="Path to config file"),
):
    """Deploy to production environment."""
    deploy_command(target=target, config_path=config)


if __name__ == "__main__":
    app()
