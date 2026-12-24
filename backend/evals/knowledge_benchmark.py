"""Mede evidência e tamanho da saída do RAG lexical sem usar rede."""

import argparse
import asyncio
import json
from pathlib import Path

from agents.tool_context import ToolContext

from app.rag.index import build_index
from app.rag.retrieval import KnowledgeQuery, KnowledgeStore
from app.tools.catalog import CatalogContext
from app.tools.knowledge import search_knowledge


ROOT = Path(__file__).resolve().parents[2]


async def run(cases: list[dict], corpus: Path) -> int:
    knowledge = KnowledgeStore(build_index(corpus))
    results = []
    for case in cases:
        if case.get("evaluation") == "conversation":
            continue
        params = KnowledgeQuery(**{key: case[key] for key in KnowledgeQuery.model_fields if key in case})
        arguments = params.model_dump_json()
        context = ToolContext(context=CatalogContext(None, knowledge=knowledge),
                              tool_name=search_knowledge.name, tool_call_id=case["id"], tool_arguments=arguments)
        raw = await search_knowledge.on_invoke_tool(context, arguments)
        passages = json.loads(raw)["passages"]
        documents = [passage["citation"].removeprefix("[RAG:").split(":")[0] for passage in passages]
        if "expected_hits" in case:
            passed = set(case["expected_hits"]).issubset(documents)
        elif case["expected_document"] is None:
            passed = not documents
        else:
            passed = bool(documents) and documents[0] == case["expected_document"] and all(
                evidence in passages[0]["text"] for evidence in case["evidence"]
            )
        results.append({
            "id": case["id"], "passed": passed, "documents": documents, "utf8_bytes": len(raw.encode("utf-8")),
        })
    passed_count = sum(result["passed"] for result in results)
    print(json.dumps({
        "passed": passed_count,
        "total": len(results),
        "passages": sum(len(result["documents"]) for result in results),
        "utf8_bytes": sum(result["utf8_bytes"] for result in results),
        "cases": results,
    }, ensure_ascii=False, indent=2))
    return int(passed_count != len(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=ROOT / "backend/tests/evaluation/knowledge-cases.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "knowledge")
    arguments = parser.parse_args()
    raise SystemExit(asyncio.run(run(json.loads(arguments.cases.read_text(encoding="utf-8")), arguments.corpus)))
