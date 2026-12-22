"""Vercel entry point: the FastAPI backend as one Vercel Function.

vercel.json sends every /api/* request here. The backend's routes have no /api prefix (the same code runs on Render
or in Docker), so this strips it: /api/v1/me → /v1/me, /api/telegram/webhook → /telegram/webhook.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.main import app as backend  # noqa: E402


async def app(scope, receive, send):
    if scope["type"] in ("http", "websocket"):
        path = scope.get("path", "")
        if path == "/api" or path.startswith("/api/"):
            scope = {**scope, "path": path[4:] or "/", "raw_path": (path[4:] or "/").encode(), "root_path": ""}
    await backend(scope, receive, send)
