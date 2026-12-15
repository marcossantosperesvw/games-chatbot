"""Confere o modelo da OpenAI antes de atualizar somente a chave e o modelo do piloto."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from dotenv import dotenv_values
from openai import APIConnectionError, APIStatusError, OpenAI


def aws(*args):
    result = subprocess.run(
        ["aws", "lambda", *args, "--function-name", "chatquest-pilot",
         "--region", "sa-east-1", "--no-cli-pager", "--output", "json"],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    return json.loads(result.stdout)


def main():
    settings = dotenv_values(Path(__file__).resolve().parents[1] / "backend" / ".env")
    key = (settings.get("OPENAI_API_KEY") or "").strip()
    model = (settings.get("OPENAI_MODEL") or "").strip()
    if not key or not model:
        sys.exit("Configure OPENAI_API_KEY e OPENAI_MODEL em backend/.env.")
    try:
        with OpenAI(api_key=key, base_url="https://api.openai.com/v1", timeout=15, max_retries=0) as api:
            api.models.retrieve(model)
    except APIStatusError as error:
        sys.exit(f"OpenAI retornou HTTP {error.status_code} ({error.code}). O Lambda permanece inalterado.")
    except APIConnectionError:
        sys.exit("Sem conexão com a OpenAI. O Lambda permanece inalterado.")

    config = aws("get-function-configuration")
    variables = config["Environment"]["Variables"]
    if variables.get("OPENAI_API_KEY") == key and variables.get("OPENAI_MODEL") == model:
        print("O modelo está acessível e a configuração do Lambda já está atualizada.")
        return
    variables.update(OPENAI_API_KEY=key, OPENAI_MODEL=model)
    with tempfile.NamedTemporaryFile(mode="w") as tmp:
        json.dump({"Variables": variables}, tmp)
        tmp.flush()
        aws("update-function-configuration", "--revision-id", config["RevisionId"],
            "--environment", f"file://{tmp.name}", "--query", "FunctionName")
    subprocess.run(["aws", "lambda", "wait", "function-updated-v2", "--region", "sa-east-1",
                    "--function-name", "chatquest-pilot"], check=True)
    print("Configuração atualizada. Envie uma mensagem pelo chat para validar a geração.")


if __name__ == "__main__":
    main()
