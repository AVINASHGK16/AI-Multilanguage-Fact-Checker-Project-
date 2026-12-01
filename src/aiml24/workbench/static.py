"""Serve the built React SPA from FastAPI after all API routes are registered."""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.requests import Request
from starlette.responses import Response


class SPAStaticFiles(StaticFiles):
    """Fall back to index.html for browser routes, never for missing API or assets."""

    async def get_response(self, path: str, scope: dict[str, object]) -> Response:
        if path.startswith("api/") or path == "api":
            raise HTTPException(status_code=404, detail="API route not found")
        response = await super().get_response(path, scope)
        if response.status_code == 404 and not Path(path).suffix and not path.startswith("assets/"):
            return await super().get_response("index.html", scope)
        return response


def attach_frontend(app: object, directory: Path) -> None:
    """Optional production-only static mount; reject incomplete image builds."""
    if not directory.is_dir() or not (directory / "index.html").is_file():
        raise RuntimeError("Configured frontend build is missing index.html")
    # Starlette mounts are ordered. The SPA must be added after every API route.
    from fastapi import FastAPI

    if not isinstance(app, FastAPI):
        raise TypeError("Expected FastAPI application")
    app.mount("/", SPAStaticFiles(directory=str(directory), html=True), name="frontend")
