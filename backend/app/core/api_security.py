"""Protege a API no limite ASGI, antes da leitura e validação pelo FastAPI."""

import asyncio
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from secrets import compare_digest
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


@dataclass(frozen=True)
class APISecuritySettings:
    production: bool
    cors_origins: tuple[str, ...]
    max_body_bytes: int
    gateway_key: bytes = field(repr=False)


def get_api_security_settings(env: Mapping[str, str] = os.environ) -> APISecuritySettings:
    environment = env.get("APP_ENV", "development")
    if environment not in {"development", "production"}:
        raise RuntimeError("APP_ENV deve ser development ou production.")
    production = environment == "production"
    gateway_key = env.get("API_GATEWAY_KEY", "")
    if (production or gateway_key) and not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", gateway_key):
        raise RuntimeError("Configure API_GATEWAY_KEY com uma chave aleatória de pelo menos 32 bytes.")

    default_origins = "" if production else "http://localhost:3000,http://127.0.0.1:3000"
    origins = tuple(value.strip() for value in env.get("CORS_ORIGINS", default_origins).split(",")
                    if value.strip())
    try:
        for origin in origins:
            parsed = urlsplit(origin)
            if (parsed.scheme not in ({"https"} if production else {"http", "https"})
                    or not parsed.hostname or "*" in origin or parsed.username is not None
                    or origin != f"{parsed.scheme}://{parsed.netloc}"
                    or parsed.port == 0 or any(char.isspace() for char in origin)):
                raise ValueError
        max_body_bytes = int(env.get("CHAT_MAX_BODY_BYTES", "262144"))
        if not 1024 <= max_body_bytes <= 3 * 1024 * 1024:
            raise ValueError
    except ValueError:
        raise RuntimeError("Configuração de CORS_ORIGINS ou CHAT_MAX_BODY_BYTES inválida.") from None
    return APISecuritySettings(production, origins, max_body_bytes, gateway_key.encode("ascii"))


class APISecurityMiddleware:
    def __init__(self, app: ASGIApp, settings: APISecuritySettings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_protected(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        headers = Headers(scope=scope)
        path = scope["path"]
        health = path == "/api/health" and scope["method"] in {"GET", "HEAD"}
        if self.settings.gateway_key and not health:
            keys = headers.getlist("X-Internal-API-Key")
            if len(keys) != 1 or not compare_digest(keys[0].encode("latin-1"), self.settings.gateway_key):
                response = JSONResponse({"detail": "Acesso à API negado."}, status_code=403)
                await response(scope, receive, send_protected)
                return

        if scope["method"] != "POST" or path.rstrip("/") != "/api/chat":
            await self.app(scope, receive, send_protected)
            return

        media_type = headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if media_type != "application/json" and not (
            media_type.startswith("application/") and media_type.endswith("+json")
        ):
            response = JSONResponse({"detail": "Envie a mensagem como JSON."}, status_code=415)
            await response(scope, receive, send_protected)
            return

        try:
            body = await self.read_chat_body(headers, receive)
        except OverflowError:
            response = JSONResponse({"detail": "O corpo da requisição excede o limite do chat."},
                                    status_code=413, headers={"X-Chat-Error": "body_limit"})
            await response(scope, receive, send_protected)
            return
        except TimeoutError:
            response = JSONResponse({"detail": "Tempo limite para receber a mensagem."}, status_code=408)
            await response(scope, receive, send_protected)
            return
        if body is None:  # O cliente encerrou a conexão durante o envio.
            return

        async def receive_buffered() -> Message:
            nonlocal body
            if body is None:
                return await receive()
            message = {"type": "http.request", "body": body}
            body = None
            return message

        await self.app(scope, receive_buffered, send_protected)

    async def read_chat_body(self, headers: Headers, receive: Receive) -> bytes | None:
        limit = self.settings.max_body_bytes
        declared = headers.get("Content-Length", "").lstrip("0")
        if declared.isascii() and declared.isdigit():
            if len(declared) > len(str(limit)) or int(declared) > limit:
                raise OverflowError
        body = bytearray()
        async with asyncio.timeout(10):
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return None
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > limit:
                    raise OverflowError
                body.extend(chunk)
                if not message.get("more_body", False):
                    return bytes(body)
