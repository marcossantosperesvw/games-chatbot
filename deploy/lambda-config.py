"""Emite a configuração sigilosa para uso pela AWS CLI."""

import json
import re
import sys
from pathlib import Path

from dotenv import dotenv_values

backend = Path(__file__).resolve().parents[1] / "backend"
settings = dotenv_values(backend / ".env")
password = dotenv_values(backend / ".env.pilot").get("PILOT_PASSWORD") or ""
if not re.fullmatch(r"[a-zA-Z0-9]{24,}", password):
    sys.exit("Configure PILOT_PASSWORD no arquivo backend/.env.pilot.")
if not all((settings.get(key) or "").strip() for key in ("OPENAI_API_KEY", "OPENAI_MODEL")):
    sys.exit("Configure a chave e o modelo da OpenAI em backend/.env.")
if sys.stdout.isatty():
    sys.exit("Use o script de publicação. A saída contém segredos.")

variables = {
    "APP_ENV": "production",
    "AWS_LAMBDA_EXEC_WRAPPER": "/opt/bootstrap",
    "AWS_LWA_READINESS_CHECK_PATH": "/api/health",
    "AWS_LWA_READINESS_CHECK_HEALTHY_STATUS": "200",
    "PILOT_PASSWORD": password,
    "RAG_ENABLED": "false",
}
for name in ("DYNAMODB_TABLE", "PUBLIC_CHAT", "OPENAI_API_KEY", "OPENAI_MODEL", "IGDB_CLIENT_ID", "IGDB_CLIENT_SECRET", "YOUTUBE_API_KEY"):
    if settings.get(name):
        variables[name] = settings[name]
print(json.dumps({"Environment": {"Variables": variables}}))
