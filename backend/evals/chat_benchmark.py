"""Coleta respostas comparáveis do backend com catálogo e cenários fixos."""

import argparse
import asyncio
import json
from dataclasses import asdict
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from uuid import NAMESPACE_URL, uuid5

import httpx
from dotenv import load_dotenv
from openai import AsyncOpenAI

from app.api.schemas import ChatRequest
from app.core.config import AISettings, get_ai_settings
from app.core.errors import AIConfigurationError, AIProviderError, AITimeoutError
from app.rag.index import build_index
from app.rag.retrieval import KnowledgeStore
from app.services import chat_service

from chat_cases import CASES, Case
from chat_catalog import BenchmarkCatalog


ROOT = Path(__file__).resolve().parents[2]

def argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Arquivo JSON novo para saída.")
    parser.add_argument("--label", required=True, help="Identificação do commit ou da execução.")
    parser.add_argument("--cases", choices=[case.id for case in CASES], nargs="+")
    parser.add_argument("--allow-paid", action="store_true", required=True, help="Autoriza chamadas à OpenAI.")
    parser.add_argument("--dotenv", type=Path, help="Arquivo local de credenciais para execução paga.")
    parser.add_argument("--corpus", type=Path, default=ROOT / "knowledge", help="Base RAG lexical.")
    return parser


def _json_content(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _input_stats(body: dict, case: Case) -> dict:
    sent = body.get("input", [])
    text = _json_content(sent)
    tool_outputs = []
    for item in sent if isinstance(sent, list) else []:
        if isinstance(item, dict) and item.get("type") == "function_call_output":
            output = item.get("output")
            try:
                result = json.loads(output)
            except (TypeError, json.JSONDecodeError):
                continue
            if isinstance(result, dict):
                tool_outputs.append({
                    "status": result.get("status"),
                    "characters": len(output),
                    "games": len(result.get("games", [])),
                    "passages": len(result.get("passages", [])),
                    "citations": [hit["citation"] for hit in result.get("passages", [])],
                })
    return {
        "input_characters": len(text),
        "instruction_characters": len(body.get("instructions") or ""),
        "has_current_message": case.message in text,
        "has_history_anchor": case.anchor in text if case.anchor else None,
        "tool_outputs": tool_outputs,
    }


def _response_stats(body: dict) -> dict:
    usage = body.get("usage")
    return {
        "usage": (
            {key: usage.get(key) for key in ("input_tokens", "output_tokens", "total_tokens")}
            if isinstance(usage, dict) else None
        ),
        "tool_calls": [
            {"name": item.get("name"), "arguments": item.get("arguments")}
            for item in body.get("output") or [] if item.get("type") == "function_call"
        ],
        "provider_model": body.get("model"),
    }


class Trace:
    def __init__(self, case: Case, *, transport: httpx.AsyncBaseTransport | None = None):
        self.case = case
        self.transport = transport
        self.calls: list[dict] = []

    async def _outgoing(self, request: httpx.Request) -> None:
        self.calls.append(_input_stats(json.loads(request.content), self.case))

    async def _incoming(self, response: httpx.Response) -> None:
        entry = self.calls[-1]
        entry["http_status"] = response.status_code
        if response.is_success:
            await response.aread()
            entry.update(_response_stats(response.json()))

    def client(self, **kwargs) -> AsyncOpenAI:
        return AsyncOpenAI(**kwargs, http_client=httpx.AsyncClient(
            transport=self.transport, event_hooks={"request": [self._outgoing], "response": [self._incoming]},
        ))


async def evaluate(
    case: Case, knowledge: KnowledgeStore, settings: AISettings, *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict:
    trace = Trace(case, transport=transport)
    request = ChatRequest(
        conversation_id=uuid5(NAMESPACE_URL, f"chatquest-benchmark/{case.id}"),
        history=case.messages(), message=case.message,
    )
    catalog = (
        None if case.integrations == "absent"
        else BenchmarkCatalog(unavailable=case.integrations == "unavailable")
    )
    started = perf_counter()
    message = None
    error = None
    with patch.object(chat_service, "AsyncOpenAI", trace.client), patch.object(
        chat_service, "get_ai_settings", return_value=settings,
    ):
        try:
            reply = await chat_service.generate_reply(
                request, catalog=catalog, knowledge=None if catalog is None else knowledge,
            )
            message = reply.model_dump(mode="json")
        except (AIProviderError, AITimeoutError, AIConfigurationError) as failure:
            error = type(failure).__name__
    elapsed_ms = round((perf_counter() - started) * 1000, 2)
    return {
        "case_id": case.id, "message": message, "error": error, "elapsed_ms": elapsed_ms,
        "calls": trace.calls,
    }


async def run(args: argparse.Namespace, settings: AISettings) -> dict:
    knowledge = KnowledgeStore(build_index(args.corpus))
    selected = [case for case in CASES if not args.cases or case.id in args.cases]
    results = []
    for case in selected:
        result = await evaluate(case, knowledge, settings)
        results.append(result)
        print(f"{case.id}: {result['error'] or 'ok'} ({len(result['calls'])} chamadas)", flush=True)
    return {
        "schema_version": 1, "label": args.label,
        "settings": settings.model_dump(exclude={"api_key"}),
        "cases": [asdict(case) for case in selected], "results": results,
    }


def main() -> int:
    parser = argument_parser()
    args = parser.parse_args()
    if args.output.exists():
        parser.error("O arquivo de saída já existe.")
    if not args.output.parent.is_dir():
        parser.error("O diretório de saída não existe.")
    if args.dotenv:
        if not args.dotenv.is_file():
            parser.error("O arquivo indicado em --dotenv não existe.")
        load_dotenv(args.dotenv)
    try:
        settings = get_ai_settings()
    except AIConfigurationError:
        parser.error("Configure credenciais, modelo e limites antes de usar --allow-paid.")
    results = asyncio.run(run(args, settings))
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(results, output, ensure_ascii=False, indent=2)
        output.write("\n")
    return int(any(item["error"] for item in results["results"]))


if __name__ == "__main__":
    raise SystemExit(main())
