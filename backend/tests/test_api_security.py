import asyncio
import logging
from datetime import UTC, datetime
from secrets import token_urlsafe
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import chat as chat_api
from app.api.schemas import AssistantMessage
from app.catalog.schemas import CatalogSearchResult
from app.main import create_app


def test_production_requires_secret(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("API_GATEWAY_KEY", "weak-test-value")
    with pytest.raises(RuntimeError, match="API_GATEWAY_KEY") as error:
        create_app()
    assert "weak-test-value" not in str(error.value)


def test_production_checks_gateway_before_body_and_disables_docs(monkeypatch):
    key = token_urlsafe(32)
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("API_GATEWAY_KEY", key)
    monkeypatch.setenv("CORS_ORIGINS", "")
    headers = {"X-Internal-API-Key": key}
    with TestClient(create_app()) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/games", params={"query": "Jogo"}).status_code == 403
        rejected = client.post("/api/chat", headers={"X-Internal-API-Key": "invalid"})
        assert rejected.status_code == 403
        assert rejected.headers["Cache-Control"] == "no-store"
        duplicate = client.post("/api/chat", headers=list(headers.items()) * 2)
        assert duplicate.status_code == 403
        assert client.post("/api/chat", headers=headers, json={}).status_code == 422
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path, headers=headers).status_code == 404


def test_cors_allows_configured_origin_without_credentials(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://chat.example")
    with TestClient(create_app()) as client:
        headers = {"Origin": "https://chat.example", "Access-Control-Request-Method": "POST",
                   "Access-Control-Request-Headers": "content-type"}
        allowed = client.options("/api/chat", headers=headers)
        assert allowed.status_code == 200
        assert allowed.headers["Access-Control-Allow-Origin"] == "https://chat.example"
        assert "Access-Control-Allow-Credentials" not in allowed.headers
        headers["Origin"] = "https://other.example"
        assert client.options("/api/chat", headers=headers).status_code == 400


def test_body_limit_counts_streamed_bytes_before_parsing(monkeypatch):
    monkeypatch.setenv("CHAT_MAX_BODY_BYTES", "1024")
    api = create_app()

    async def chunks():
        yield b" " * 800
        yield b" " * 225
        pytest.fail("A API continuou lendo depois de exceder o limite.")

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api),
                                     base_url="http://test") as client:
            headers = {"Content-Type": "application/json"}
            streamed = await client.post("/api/chat", content=chunks(), headers=headers)
            declared = await client.post("/api/chat", content=b" " * 1025, headers=headers)
            boundary = await client.post("/api/chat", content=b"{}" + b" " * 1022, headers=headers)
            assert streamed.status_code == declared.status_code == 413
            assert streamed.headers["X-Chat-Error"] == "body_limit"
            assert boundary.status_code == 422
            assert (await client.post("/api/chat", content=b"{}")).status_code == 415

    asyncio.run(scenario())


def test_validation_omits_submitted_values_and_unknown_fields():
    with TestClient(create_app()) as client:
        response = client.post("/api/chat", json={"conversation_id": "private-input",
                                                  "private-field": "private-value", "message": 123})
        assert response.status_code == 422
        assert "private-" not in response.text
        assert '"input"' not in response.text
        assert ["body", "conversation_id"] in [item["loc"] for item in response.json()["detail"]]


def test_catalog_rate_limit_has_own_budget_and_rejects_before_provider(monkeypatch):
    monkeypatch.setenv("CATALOG_REQUESTS_PER_MINUTE", "1")
    api = create_app()
    searches = []

    async def search(params):
        searches.append(params.query)
        return CatalogSearchResult(query=params.query, games=[], retrieved_at=datetime.now(UTC))

    async def reply(*args, **kwargs):
        return AssistantMessage(content="Resposta simulada.")

    monkeypatch.setattr(chat_api, "generate_reply", reply)
    with TestClient(api) as client:
        monkeypatch.setattr(api.state.catalog, "search", search)
        assert client.get("/api/games", params={"query": "Primeiro jogo"}).status_code == 200
        limited = client.get("/api/games", params={"query": "Outro jogo"},
                             headers={"X-Forwarded-For": "198.51.100.2"})
        assert limited.status_code == 429
        assert int(limited.headers["Retry-After"]) > 0
        assert searches == ["Primeiro jogo"]
        assert client.post("/api/chat", json={"conversation_id": str(uuid4()),
                                             "message": "Oi"}).status_code == 200


def test_provider_child_loggers_redact_sensitive_details(caplog):
    with caplog.at_level(logging.DEBUG):
        logging.getLogger("openai._base_client").warning("private-provider-content")
        logging.getLogger("httpcore.connection").warning("private-connection-content")
        logging.getLogger("httpx").warning("private-request-url")
    assert "private-" not in caplog.text
    assert len(caplog.records) == 3
