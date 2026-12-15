"""Entrada do piloto HTTPS com o frontend exportado na mesma origem."""

import os
from base64 import b64encode
from pathlib import Path
from secrets import compare_digest, token_urlsafe

from fastapi import FastAPI
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.application import create_app
from app.core.api_security import get_api_security_settings
from app.core.config import get_ai_settings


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

        values = Headers(scope=scope).getlist("authorization")
        scheme, _, token = values[0].partition(" ") if len(values) == 1 else ("", "", "")
        if scheme.lower() != "basic" or not compare_digest(token.encode("latin-1"), self.token):
            response = Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="ChatQuest"'})
            await response(scope, receive, protected_send)
            return

        headers = MutableHeaders(scope=scope)
        del headers["authorization"]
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
