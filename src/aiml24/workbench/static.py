"""Opt-in deployment of the compiled frontend alongside the FastAPI API."""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.responses import Response


class SPAStaticFiles(StaticFiles):
    """SPA routing for extensionless UI paths; never turn missing APIs into HTML."""

    async def get_response(self, path: str, scope: MutableMapping[str, Any]) -> Response:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found")
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or Path(path).suffix or path.startswith("assets/"):
                raise
            return await super().get_response("index.html", scope)


def attach_frontend(app: FastAPI, directory: Path) -> None:
    """Mount the built frontend last, with no fabricated model or evidence data."""
    if not directory.is_dir() or not (directory / "index.html").is_file():
        raise RuntimeError("Configured frontend build is missing index.html")
    app.mount("/", SPAStaticFiles(directory=str(directory), html=True), name="frontend")
