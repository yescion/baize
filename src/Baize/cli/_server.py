from __future__ import annotations

import json
from typing import Any

from Baize.cli.config import BaizeConfig, resolve_graph


def create_app(config: BaizeConfig):
    graphs: dict[str, Any] = {}
    for name, path in config.graphs.items():
        try:
            graphs[name] = resolve_graph(path)
        except Exception as e:
            print(f"Warning: Could not load graph '{name}': {e}")

    async def app(scope, receive, send):
        if scope["type"] == "http":
            method = scope["method"]
            path = scope["path"]

            if method == "GET" and path == "/":
                await _json_response(send, 200, {
                    "status": "running",
                    "graphs": list(graphs.keys()),
                })
            elif method == "GET" and path == "/health":
                await _json_response(send, 200, {"status": "healthy"})
            elif method == "POST" and path.startswith("/graphs/"):
                graph_name = path.split("/graphs/")[1].split("/")[0]
                action = path.split("/")[-1] if path.count("/") > 2 else "invoke"

                if graph_name not in graphs:
                    await _json_response(send, 404, {"error": f"Graph '{graph_name}' not found"})
                    return

                body = await _read_body(receive)
                try:
                    input_data = json.loads(body) if body else {}
                except json.JSONDecodeError:
                    await _json_response(send, 400, {"error": "Invalid JSON"})
                    return

                graph = graphs[graph_name]
                config_data = input_data.pop("config", None)

                try:
                    if action == "stream":
                        events = []
                        for event in graph.stream(input_data, config=config_data):
                            events.append({"node": event[0], "data": event[1]})
                        await _json_response(send, 200, {"events": events})
                    else:
                        result = graph.invoke(input_data, config=config_data)
                        await _json_response(send, 200, result)
                except Exception as e:
                    await _json_response(send, 500, {"error": str(e)})
            else:
                await _json_response(send, 404, {"error": "Not found"})

    return app


async def _json_response(send, status: int, body: dict) -> None:
    data = json.dumps(body, ensure_ascii=False, default=str).encode()
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [
            [b"content-type", b"application/json"],
            [b"content-length", str(len(data)).encode()],
        ],
    })
    await send({
        "type": "http.response.body",
        "body": data,
    })


async def _read_body(receive) -> bytes:
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if not message.get("more_body", False):
            break
    return body
