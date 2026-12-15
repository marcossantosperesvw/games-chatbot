# syntax=docker/dockerfile:1
FROM node:24.21.0-bookworm-slim AS frontend-build
WORKDIR /workspace/frontend
COPY frontend/package.json frontend/package-lock.json ./
COPY frontend/scripts ./scripts
COPY frontend/vendor ./vendor
RUN npm ci
COPY frontend/next.config.ts frontend/tsconfig.json ./
COPY frontend/src ./src
COPY frontend/public ./public
COPY shared/trusted-stores.json /workspace/shared/
ENV NEXT_TELEMETRY_DISABLED=1 STATIC_EXPORT=1 NEXT_PUBLIC_API_URL=""
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.12.17 AS uv
FROM python:3.14-slim-bookworm AS backend-build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app/backend
COPY backend/.python-version backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-python-downloads

FROM python:3.14-slim-bookworm
WORKDIR /app/backend
COPY --from=backend-build /app/backend/.venv ./.venv
COPY backend/app ./app
COPY shared/trusted-stores.json /app/shared/
COPY --from=frontend-build /workspace/frontend/out /app/frontend/out
ENV APP_ENV=production PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 CORS_ORIGINS=""
USER 10001:10001
EXPOSE 8080
CMD [".venv/bin/python", "-m", "uvicorn", "app.deployment:create_pilot_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--no-proxy-headers", "--no-access-log"]
