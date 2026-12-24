"""O benchmark usa o SDK real sob transporte de teste, sem chamadas pagas."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.api.schemas import ChatRequest
from app.catalog.errors import CatalogProviderError
from app.catalog.schemas import CatalogDiscoveryQuery
from app.core.config import AISettings
from app.rag.index import build_index
from app.rag.retrieval import KnowledgeStore


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "backend" / "evals"))
    import chat_benchmark
    import chat_review

    return chat_benchmark, chat_review


def test_benchmark_cases_are_valid_distinct_chat_requests(modules):
    benchmark, _ = modules
    assert len({case.id for case in benchmark.CASES}) == len(benchmark.CASES) >= 15
    assert sum(bool(case.history) for case in benchmark.CASES) >= 8
    for case in benchmark.CASES:
        request = ChatRequest(
            conversation_id="25152b5b-4e3d-4b71-b081-9dbc41ad266f",
            message=case.message, history=case.messages(),
        )
        assert request.history == [] or request.history[-1].role == "assistant"
        if case.anchor:
            assert any(case.anchor in item.content for item in request.history)
        assert len(request.message) + sum(len(item.content) for item in request.history) <= 24000


def test_fixed_catalog_filters_and_simulated_outage(modules):
    benchmark, _ = modules
    params = CatalogDiscoveryQuery(platform="Switch", genre="Puzzle", game_mode="Co-operative")
    games = asyncio.run(benchmark.BenchmarkCatalog().search(params)).games
    assert {item.name for item in games} == {"It Takes Two", "Unravel Two"}
    with pytest.raises(CatalogProviderError):
        asyncio.run(benchmark.BenchmarkCatalog(unavailable=True).search(params))


def mock_response(index, output, *, usage):
    return httpx.Response(200, json={
        "id": f"resp_{index}", "model": "test-model", "object": "response", "created_at": 1,
        "status": "completed", "output": output, "parallel_tool_calls": False, "tools": [],
        "tool_choice": "auto", "usage": {
            "input_tokens": usage[0], "output_tokens": usage[1], "total_tokens": sum(usage),
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    })


def output_message(text):
    return [{
        "id": "msg_test", "type": "message", "role": "assistant", "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }]


def test_benchmark_records_usage_and_tool_result_without_credentials(modules):
    benchmark, _ = modules
    case = next(case for case in benchmark.CASES if case.id == "rag-continuacao")
    knowledge = KnowledgeStore(build_index(ROOT / "knowledge"))
    settings = AISettings(api_key="private-test-credential", model="test-model")
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        assert body["store"] is False
        if len(calls) == 1:
            return mock_response(1, output_message("JOGOS"), usage=(300, 5))
        if len(calls) == 2:
            return mock_response(2, [{
                "id": "fc_test", "call_id": "call_test", "type": "function_call", "status": "completed",
                "name": "search_knowledge", "arguments": json.dumps({
                    "query": "Steam Remote Play Together amigo precisa comprar o jogo multiplayer local",
                    "product": "Steam", "game": None, "platform": None, "game_version": None,
                }),
            }], usage=(900, 30))
        return mock_response(3, output_message("Para jogos compatíveis, a transmissão é feita pelo anfitrião."), usage=(1250, 18))

    result = asyncio.run(benchmark.evaluate(case, knowledge, settings, transport=httpx.MockTransport(handler)))

    assert result["error"] is None
    assert len(result["calls"]) == 3
    assert result["calls"][0]["has_current_message"] is True
    assert result["calls"][1]["has_history_anchor"] is True
    assert result["calls"][2]["tool_outputs"][0]["status"] == "ok"
    assert result["calls"][2]["tool_outputs"][0]["citations"]
    assert sum(call["usage"]["total_tokens"] for call in result["calls"]) == 2503
    assert "private-test-credential" not in json.dumps(result)


def test_benchmark_reports_failed_provider_status_without_body(modules):
    benchmark, _ = modules
    settings = AISettings(api_key="private-test-credential", model="test-model")
    knowledge = KnowledgeStore(build_index(ROOT / "knowledge"))
    transport = httpx.MockTransport(lambda _: httpx.Response(429, json={"error": "private-provider-detail"}))
    result = asyncio.run(benchmark.evaluate(benchmark.CASES[0], knowledge, settings, transport=transport))
    assert result["error"] == "AIProviderError"
    assert result["message"] is None
    assert result["calls"][0]["http_status"] == 429
    assert "private-provider-detail" not in json.dumps(result)


def test_blind_review_withholds_labels_and_aggregates_completed_grades(modules):
    _, review = modules
    case = {"id": "example", "history": [], "message": "", "criteria": "", "critical": ""}
    before = {
        "label": "before", "settings": {"model": "test-model"}, "cases": [case],
        "results": [{"case_id": "example", "message": {"content": "Primeira resposta"}, "error": None}],
    }
    after = before | {
        "label": "after",
        "results": [{"case_id": "example", "message": {"content": "Segunda resposta"}, "error": None}],
    }
    sheet, key = review.prepare(before, after, 14)
    assert "before" not in json.dumps(sheet) and "after" not in json.dumps(sheet)
    with pytest.raises(ValueError, match="Preencha"):
        review.summarize(sheet, key)
    for side, label in key["answers"]["example"].items():
        answer = sheet[0][side]
        answer["scores"] = dict.fromkeys(review.DIMENSIONS, 4 if label == "after" else 3)
        answer["critical"] = label == "before"
    summary = review.summarize(sheet, key)
    assert summary["relative_change_percent"] == pytest.approx(100 / 3)
    assert summary["versions"]["after"]["overall"] == 4
    assert summary["versions"]["before"]["critical_cases"] == ["example"]
