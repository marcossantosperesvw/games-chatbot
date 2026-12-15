"""Entrada do piloto HTTPS com o frontend exportado na mesma origem."""

import os
from base64 import b64encode
from hmac import compare_digest
from pathlib import Path

from fastapi import Request, Response
from starlette.staticfiles import StaticFiles

from app.core.config import get_ai_settings
from app.main import app


class NextExport(StaticFiles):
    def lookup_path(self, path: str):
        # O Next exporta tanto <rota>.html quanto um diretório com os dados da rota.
        if path != "." and not Path(path).suffix:
            page, info = super().lookup_path(f"{path}.html")
            if info:
                return page, info
        return super().lookup_path(path)


password = os.getenv("PILOT_PASSWORD", "")
if len(password) < 24 or not password.isascii() or not password.isalnum():
    raise RuntimeError("Defina PILOT_PASSWORD com pelo menos 24 caracteres alfanuméricos ASCII.")

get_ai_settings()
expected_token = b64encode(f"piloto:{password}".encode("ascii"))
frontend_dir = Path(__file__).resolve().parents[2] / "frontend" / "out"
if not (frontend_dir / "index.html").is_file():
    raise RuntimeError("Gere o frontend com STATIC_EXPORT=1 antes de iniciar o piloto.")


@app.middleware("http")
async def require_pilot_access(request: Request, call_next):
    if request.method == "GET" and request.url.path == "/api/health":
        return await call_next(request)

    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "basic" or not compare_digest(token.encode("utf-8"), expected_token):
        return Response(
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Chat Jogos"', "Cache-Control": "no-store"},
        )

    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


app.mount("/", NextExport(directory=frontend_dir, html=True))
