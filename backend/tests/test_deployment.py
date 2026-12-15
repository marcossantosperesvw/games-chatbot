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


def test_public_session_history(monkeypatch, tmp_path):
    from app.services.session_history import SessionHistory

    class Dynamo:
        class exceptions:
            class ConditionalCheckFailedException(Exception):
                pass

        def __init__(self):
            self.items = []
            self.reject = False

        def update_item(self, **params):
            if self.reject:
                raise self.exceptions.ConditionalCheckFailedException

        def put_item(self, Item, **kwargs):
            self.items.append(Item)

        def query(self, ExpressionAttributeValues, **kwargs):
            owner = ExpressionAttributeValues[":session"]
            return {"Items": [i for i in self.items if i["session_id"] == owner]}

    async def reply(*args, **kwargs):
        return AssistantMessage(content="Portal 2")

    db = Dynamo()
    monkeypatch.setattr(chat, "generate_reply", reply)
    monkeypatch.setattr("app.deployment.open_history", lambda name: SessionHistory(db, name))
    monkeypatch.setenv("PILOT_PASSWORD", token_hex(16))
    monkeypatch.setenv("PUBLIC_CHAT", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "teste-local")
    monkeypatch.setenv("OPENAI_MODEL", "modelo-teste")
    monkeypatch.delenv("DYNAMODB_TABLE", raising=False)
    (tmp_path / "index.html").write_text("ChatQuest")
    with pytest.raises(RuntimeError, match="DYNAMODB_TABLE"):
        create_pilot_app(tmp_path)
    monkeypatch.setenv("DYNAMODB_TABLE", "test")
    with TestClient(create_pilot_app(tmp_path), base_url="https://testserver") as client:
        assert client.get("/api/session").status_code == 401
        assert client.get("/").text == "ChatQuest"
        info = client.get("/api/session").json()
        assert info["session"] is None
        headers = {"X-Chat-Session": info["id"]}
        body = {"conversation_id": str(uuid4()), "message": "Jogo para dois?"}
        assert client.post("/api/chat", json=body).status_code == 401
        assert client.post("/api/chat", json=body, headers=headers).status_code == 200
        assert client.get("/").status_code == 200
        saved = client.get("/api/session").json()["session"]["conversations"][0]
        assert [m["content"] for m in saved["messages"]] == ["Jogo para dois?", "Portal 2"]
        assert 0 < info["remaining"] <= 28800
        deadline = db.items[0]["expires_at"]["N"]
        db.reject = True
        assert client.post("/api/chat", json=body, headers=headers).status_code == 429
        db.items[0]["expires_at"]["N"] = "1"
        assert client.get("/api/session").json()["session"] is None
        db.items[0]["expires_at"]["N"] = deadline
        client.cookies.clear()
        client.get("/")
        other = client.get("/api/session").json()
        assert other["id"] != info["id"] and other["session"] is None
        assert client.post("/api/chat", json=body, headers=headers).status_code == 401
