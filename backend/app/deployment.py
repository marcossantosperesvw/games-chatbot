"""Entrada do piloto HTTPS com o frontend exportado na mesma origem."""

import asyncio
import hmac
import os
import time
from base64 import b64encode
from pathlib import Path
from secrets import compare_digest, token_urlsafe

from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import ClientDisconnect
from starlette.responses import HTMLResponse, RedirectResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.application import create_app
from app.core.api_security import get_api_security_settings
from app.core.config import get_ai_settings


COOKIE = "__Host-chatquest"
SESSION_SECONDS = 8 * 3600
LOGIN_HTML = Path(__file__).with_name("pilot_login.html").read_text(encoding="utf-8")


def login_page(*, failed: bool = False) -> HTMLResponse:
    feedback = '<p role="alert">Senha inválida. Tente novamente.</p>' if failed else ""
    return HTMLResponse(
        LOGIN_HTML.replace("<!-- feedback -->", feedback), status_code=401,
        headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'"},
    )


class NextExport(StaticFiles):
    def lookup_path(self, path: str):
        # O Next exporta tanto <rota>.html quanto um diretório com os dados da rota.
        if path != "." and not Path(path).suffix:
            page, info = super().lookup_path(f"{path}.html")
            if info:
                return page, info
        return super().lookup_path(path)


class PilotGateway:
    """Autentica antes de ler o corpo e mantém a chave interna no processo."""

    def __init__(self, app: ASGIApp, password: str, gateway_key: bytes):
        self.app = app
        self.token = b64encode(f"piloto:{password}".encode("ascii"))
        self.gateway_key = gateway_key
        self.password = password.encode("ascii")

    def session_token(self, expires: int) -> str:
        # A chave efêmera da API muda a cada instância. A sessão vale em todas elas.
        signature = hmac.digest(self.password, f"chatquest:{expires}".encode(), "sha256")
        return f"{expires}.{signature.hex()}"

    def valid_session(self, value: str) -> bool:
        expires = value.partition(".")[0]
        return (len(expires) == 10 and value.isascii() and expires.isdigit()
                and int(expires) > time.time() and compare_digest(value, self.session_token(int(expires))))

    async def login(self, request: Request) -> Response:
        if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
            return Response(status_code=415)
        data = bytearray()
        try:
            async with asyncio.timeout(10):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > 1024:
                        return Response(status_code=413)
                    data.extend(chunk)
        except (ClientDisconnect, TimeoutError):
            return Response(status_code=408)
        values = parse_qs(data.decode("utf-8", errors="replace")).get("password", [])
        if len(values) != 1 or not compare_digest(values[0].encode(), self.password):
            return login_page(failed=True)
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE, self.session_token(int(time.time()) + SESSION_SECONDS),
                            max_age=SESSION_SECONDS, secure=True, httponly=True, samesite="strict")
        return response

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def protected_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "private, no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            await send(message)

        if scope["method"] == "GET" and scope["path"] == "/api/health":
            await self.app(scope, receive, protected_send)
            return

        request = Request(scope, receive)
        if request.method == "POST" and scope["path"] == "/login":
            response = await self.login(request)
            await response(scope, receive, protected_send)
            return

        values = request.headers.getlist("authorization")
        scheme, _, token = values[0].partition(" ") if len(values) == 1 else ("", "", "")
        basic = scheme.lower() == "basic" and compare_digest(token.encode("latin-1"), self.token)
        if not basic and not self.valid_session(request.cookies.get(COOKIE, "")):
            if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
                response = login_page()
            else:
                response = Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="ChatQuest"'})
            await response(scope, receive, protected_send)
            return

        headers = MutableHeaders(scope=scope)
        del headers["authorization"]
        del headers["cookie"]
        # A atribuição substitui todas as cópias que vieram do navegador.
        headers["X-Internal-API-Key"] = self.gateway_key.decode("ascii")
        await self.app(scope, receive, protected_send)


def create_pilot_app(frontend_dir: Path = Path(__file__).resolve().parents[2] / "frontend" / "out") -> FastAPI:
    password = os.getenv("PILOT_PASSWORD", "")
    if len(password) < 24 or not password.isascii() or not password.isalnum():
        raise RuntimeError("Defina PILOT_PASSWORD com pelo menos 24 caracteres alfanuméricos ASCII.")
    get_ai_settings()
    if not (frontend_dir / "index.html").is_file():
        raise RuntimeError("Gere o frontend com STATIC_EXPORT=1 antes de iniciar o piloto.")

    settings = get_api_security_settings({
        **os.environ, "APP_ENV": "production", "CORS_ORIGINS": "", "API_GATEWAY_KEY": token_urlsafe(32),
    })
    app = create_app(settings)
    app.add_middleware(PilotGateway, password=password, gateway_key=settings.gateway_key)
    app.mount("/", NextExport(directory=frontend_dir, html=True))
    return app
