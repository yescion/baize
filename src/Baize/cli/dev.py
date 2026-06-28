from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

from Baize.cli.config import load_config


def dev_command(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = True,
    config_path: str = "baize.json",
) -> None:
    config = load_config(Path(config_path))

    for key, value in config.env.items():
        resolved = value
        if value.startswith("${") and value.endswith("}"):
            env_key = value[2:-1]
            resolved = os.environ.get(env_key, "")
        os.environ[key] = resolved

    for dep in config.dependencies:
        dep_path = str(Path(dep).resolve())
        if dep_path not in sys.path:
            sys.path.insert(0, dep_path)

    print(f"Starting Baize dev server at http://{host}:{port}")
    print(f"Graphs: {list(config.graphs.keys())}")

    if reload:
        print("Hot reload enabled - watching for file changes...")

    try:
        import uvicorn
        from Baize.cli._server import create_app

        app = create_app(config)
        uvicorn.run(
            app,
            host=host,
            port=port,
            reload=reload,
            reload_dirs=[str(Path(d).resolve()) for d in config.dependencies] if reload else None,
        )
    except ImportError:
        print("uvicorn not installed. Install with: pip install baize-graph[cli]")
        print("Falling back to basic server mode...")
        _basic_serve(config, host, port)


def _basic_serve(config, host: str, port: int) -> None:
    import http.server
    import json

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            response = {
                "status": "running",
                "graphs": list(config.graphs.keys()),
            }
            self.wfile.write(json.dumps(response).encode())

        def log_message(self, format, *args):
            print(f"[Baize Dev] {args[0]}")

    server = http.server.HTTPServer((host, port), Handler)
    print(f"Basic server running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()
