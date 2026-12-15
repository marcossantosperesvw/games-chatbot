import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.chat import router as chat_router
from app.api.catalog import router as catalog_router
from app.catalog.igdb_client import IGDBClient
from app.core.api_security import APISecurityMiddleware, APISecuritySettings, get_api_security_settings
from app.core.logging import configure_provider_logging
from app.core.usage_limits import Admission, ChatAdmission, get_catalog_usage_settings, get_usage_settings
from app.rag.config import get_rag_settings
from app.rag.errors import RagError
from app.rag.index import load_index
from app.rag.retrieval import KnowledgeStore
from app.videos.youtube import YouTubeClient, VideoUnavailable, get_video_settings

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
configure_provider_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.chat_admission = ChatAdmission(get_usage_settings())
    app.state.catalog_admission = Admission(get_catalog_usage_settings())
    app.state.knowledge = None
    try:
        settings = get_rag_settings()
        if settings.enabled:
            app.state.knowledge = KnowledgeStore(
                load_index(settings.index_path, allow_synthetic=settings.allow_synthetic),
                min_score=settings.min_score,
            )
    except RagError:
        logging.getLogger(__name__).warning("RAG indisponível: confira configuração e índice local.")
    async with httpx.AsyncClient(follow_redirects=False) as http:
        app.state.videos = None
        video_maintenance = None
        try:
            video_settings = get_video_settings()
            if video_settings:
                app.state.videos = YouTubeClient(http, video_settings)
                video_maintenance = asyncio.create_task(app.state.videos.maintain_cache())
        except VideoUnavailable:
            logging.getLogger(__name__).warning("YouTube indisponível: confira a configuração local.")
        app.state.catalog = IGDBClient(http)
        maintenance = asyncio.create_task(app.state.catalog.maintain_token())
        try:
            yield
        finally:
            if video_maintenance:
                video_maintenance.cancel()
                with suppress(asyncio.CancelledError):
                    await video_maintenance
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance


async def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    details = []
    for item in error.errors()[:20]:
        location = item["loc"]
        if item["type"] == "extra_forbidden":
            location = location[:-1]  # A chave desconhecida também veio do cliente.
        details.append({"loc": location, "msg": "Valor inválido.", "type": item["type"]})
    return JSONResponse({"detail": details}, status_code=422)


def create_app(settings: APISecuritySettings | None = None) -> FastAPI:
    settings = settings or get_api_security_settings()
    api = FastAPI(
        title="Chatbot API", lifespan=lifespan,
        openapi_url=None if settings.production else "/openapi.json",
        redirect_slashes=False,
    )
    api.add_exception_handler(RequestValidationError, invalid_request)
    api.add_middleware(APISecurityMiddleware, settings=settings)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Chat-Error", "Retry-After"],
    )
    api.include_router(chat_router)
    api.include_router(catalog_router)

    @api.get("/api/health")
    def health_check():
        return {"status": "online", "message": "Chatbot backend running successfully!"}

    return api
