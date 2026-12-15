from secrets import token_hex
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import chat
from app.api.schemas import AssistantMessage
from app.deployment import create_pilot_app


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    password = token_hex(16)
    monkeypatch.setenv("PILOT_PASSWORD", password)
    monkeypatch.setenv("OPENAI_API_KEY", "teste-local")
    monkeypatch.setenv("OPENAI_MODEL", "modelo-teste")
    monkeypatch.setenv("IGDB_CLIENT_ID", "")
    monkeypatch.setenv("IGDB_CLIENT_SECRET", "")
    monkeypatch.setenv("YOUTUBE_API_KEY", "")
    monkeypatch.setenv("CHAT_MAX_BODY_BYTES", "1024")
    (tmp_path / "index.html").write_text("ChatQuest")
    (tmp_path / "privacidade").mkdir()
    (tmp_path / "privacidade.html").write_text("Privacidade")
    with TestClient(create_pilot_app(tmp_path), base_url="https://testserver") as client:
        yield client, ("piloto", password)


def test_only_health_is_public(pilot):
    client, auth = pilot
    assert client.get("/api/health").json()["status"] == "online"
    for path in ("/", "/privacidade", "/api/games", "/docs", "/openapi.json"):
        response = client.get(path, headers={"X-Internal-API-Key": token_hex(32)})
        assert response.status_code == 401
        assert response.headers["www-authenticate"].startswith("Basic ")
    assert client.post("/api/chat", content=b"x" * 2000).status_code == 401
    assert client.get("/", auth=("piloto", "invalida")).status_code == 401
    assert client.get("/", auth=auth).text == "ChatQuest"
    page = client.get("/privacidade", auth=auth)
    assert page.text == "Privacidade"
    assert page.headers["x-frame-options"] == "DENY"
    assert "no-store" in page.headers["cache-control"]
    for path in ("/openapi.json", "/docs", "/redoc"):
        assert client.get(path, auth=auth).status_code == 404


def test_authenticated_chat_keeps_api_protections(pilot, monkeypatch):
    client, auth = pilot

    async def reply(*args, **kwargs):
        return AssistantMessage(content="Resposta simulada.")

    monkeypatch.setattr(chat, "generate_reply", reply)
    assert client.post("/api/chat", auth=auth, content=b"{}").status_code == 415
    assert client.post("/api/chat", auth=auth, json={"message": "x" * 1025}).status_code == 413
    response = client.post(
        "/api/chat", auth=auth, json={"conversation_id": str(uuid4()), "message": "Oi"},
        headers=[("X-Internal-API-Key", "externa"), ("X-Internal-API-Key", "repetida")],
    )
    assert response.status_code == 200
    assert response.json()["message"]["content"] == "Resposta simulada."
    assert "x-internal-api-key" not in response.headers


def test_pilot_requires_password_and_export(monkeypatch, tmp_path):
    monkeypatch.setenv("PILOT_PASSWORD", "fraca")
    with pytest.raises(RuntimeError, match="PILOT_PASSWORD"):
        create_pilot_app(tmp_path)
    monkeypatch.setenv("PILOT_PASSWORD", token_hex(16))
    monkeypatch.setenv("OPENAI_API_KEY", "teste-local")
    monkeypatch.setenv("OPENAI_MODEL", "modelo-teste")
    with pytest.raises(RuntimeError, match="STATIC_EXPORT"):
        create_pilot_app(tmp_path)


def test_browser_session_requires_password_and_rejects_tampering(pilot):
    client, auth = pilot
    page = client.get("/", headers={"Accept": "text/html"})
    assert page.status_code == 401
    assert 'action="/login"' in page.text
    assert client.post("/login", data={"password": "incorreta"}).status_code == 401
    assert client.post("/login", data={"password": "a" * 1024}).status_code == 413
    assert client.post("/login", json={}).status_code == 415
    login = client.post("/login", data={"password": auth[1]}, follow_redirects=False)
    assert login.status_code == 303
    cookie = login.headers["set-cookie"]
    assert all(item in cookie for item in ("Secure", "HttpOnly", "SameSite=strict", "Path=/"))
    assert auth[1] not in cookie
    assert client.get("/").text == "ChatQuest"
    assert client.post("/api/chat", json={}).status_code == 422
    assert client.get("/", headers={"Cookie": "__Host-chatquest=9999999999.invalid"}).status_code == 401
