"""Staging frontend mount preserves real API routes and avoids missing-route SPA masking."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aiml24.workbench.api import create_app


def test_built_frontend_served_without_masking_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "index.html").write_text(
        "<!doctype html><title>AIML-24 staging</title>", encoding="utf-8"
    )
    (site / "assets" / "app.js").write_text("console.log('staging')", encoding="utf-8")
    monkeypatch.setenv("AIML24_FRONTEND_DIST", str(site))
    client = TestClient(create_app())
    assert client.get("/").status_code == 200
    assert "AIML-24 staging" in client.get("/").text
    assert client.get("/workspace").status_code == 200
    assert client.get("/assets/app.js").text == "console.log('staging')"
    assert client.get("/assets/absent.js").status_code == 404
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/not-a-route").status_code == 404
    response = client.post("/api/v1/claims/process", json={"statement": "NMMSS test"})
    assert response.status_code == 200
    assert response.json()["processing_status"] == "corpus_not_ready"


def test_missing_frontend_build_fails_explicitly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AIML24_FRONTEND_DIST", str(tmp_path / "missing"))
    with pytest.raises(RuntimeError, match="missing index.html"):
        create_app()


def test_no_static_setting_keeps_api_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AIML24_FRONTEND_DIST", raising=False)
    client = TestClient(create_app())
    assert client.get("/api/health").status_code == 200
    assert client.get("/").status_code == 404
