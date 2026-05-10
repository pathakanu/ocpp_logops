"""Mode B: HTTP server that receives log lines POSTed by CPO infrastructure."""
import asyncio
import os
from typing import Callable, Awaitable

from fastapi import FastAPI, Request, HTTPException, Header
import uvicorn


def build_http_app(on_line: Callable[[str], Awaitable[None]]) -> FastAPI:
    app = FastAPI(title="Urjza Log Ingest Receiver", docs_url=None, redoc_url=None)
    api_key = os.environ.get("COLLECTOR_API_KEY", "")

    @app.post("/ingest/lines")
    async def receive_lines(request: Request, x_api_key: str = Header(default="")):
        if api_key and x_api_key != api_key:
            raise HTTPException(status_code=401, detail="invalid api key")
        body = await request.body()
        text = body.decode(errors="replace")
        tasks = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                tasks.append(on_line(stripped))
        if tasks:
            await asyncio.gather(*tasks)
        return {"accepted": len(tasks)}

    return app


async def run_http_receiver(on_line: Callable[[str], Awaitable[None]]) -> None:
    port = int(os.environ.get("COLLECTOR_HTTP_PORT", "9000"))
    app = build_http_app(on_line)
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="warning")
    server = uvicorn.Server(config)
    await server.serve()
