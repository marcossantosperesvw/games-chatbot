"""Embaralha pares de respostas para revisão cega e agrega as notas depois."""

import argparse
import json
import random
from pathlib import Path
from statistics import mean

DIMENSIONS = ("relevancia", "profundidade", "precisao", "continuidade", "personalizacao", "naturalidade")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, data: dict | list) -> None:
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False)
        stream.write("\n")


def prepare(before: dict, after: dict, seed: int) -> tuple[list[dict], dict]:
    if before["cases"] != after["cases"] or before["settings"] != after["settings"]:
        raise ValueError("As duas coletas precisam usar os mesmos casos e configurações.")
    labels = [before["label"], after["label"]]
    if labels[0] == labels[1]:
        raise ValueError("Use identificadores diferentes nas duas coletas.")
    rng = random.Random(seed)
    cases = before["cases"]
    expected_ids = [case["id"] for case in cases]
    if not cases or len(set(expected_ids)) != len(cases):
        raise ValueError("Os casos precisam ter identificadores únicos.")
    results = [run["results"] for run in (before, after)]
    if any([item["case_id"] for item in group] != expected_ids for group in results):
        raise ValueError("As duas coletas precisam conter um resultado para cada caso, em ordem.")
    sheet = []
    key = {}
    for case, left, right in zip(cases, *results, strict=True):
        pair = [(labels[0], left), (labels[1], right)]
        rng.shuffle(pair)
        row = {
            "id": case["id"], "history": case["history"], "message": case["message"],
            "criteria": case["criteria"], "critical_example": case["critical"],
        }
        key[case["id"]] = {}
        for side, (label, result) in zip(("A", "B"), pair, strict=True):
            key[case["id"]][side] = label
            row[side] = {
                "reply": result["message"], "error": result["error"],
                "scores": dict.fromkeys(DIMENSIONS), "critical": None, "observation": "",
            }
        sheet.append(row)
    return sheet, {"labels": labels, "answers": key}


def summarize(sheet: list[dict], key: dict) -> dict:
    labels = key["labels"]
    if [row["id"] for row in sheet] != list(key["answers"]):
        raise ValueError("A folha revisada precisa conter todos os pares na ordem original.")
    grouped: dict[str, list[dict]] = {label: [] for label in labels}
    for row in sheet:
        for side in ("A", "B"):
            answer = row[side]
            scores = answer["scores"]
            if set(scores) != set(DIMENSIONS) or not all(
                type(score) is int and 1 <= score <= 5 for score in scores.values()
            ) or type(answer["critical"]) is not bool:
                raise ValueError(f"Preencha as seis notas e a marcação crítica em {row['id']} {side}.")
            label = key["answers"][row["id"]][side]
            grouped[label].append({
                "id": row["id"], "scores": scores, "critical": answer["critical"],
                "error": answer["error"], "observation": answer["observation"],
            })
    aggregates = {}
    for label, answers in grouped.items():
        aggregates[label] = {
            "dimensions": {
                name: mean(item["scores"][name] for item in answers) for name in DIMENSIONS
            },
            "overall": mean(score for item in answers for score in item["scores"].values()),
            "critical_cases": [item["id"] for item in answers if item["critical"]],
            "provider_errors": [item["id"] for item in answers if item["error"]],
            "cases": answers,
        }
    before, after = (aggregates[label]["overall"] for label in labels)
    return {"versions": aggregates, "relative_change_percent": (after - before) / before * 100}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    collector = commands.add_parser("prepare")
    collector.add_argument("before", type=Path)
    collector.add_argument("after", type=Path)
    collector.add_argument("--seed", type=int, required=True)
    aggregator = commands.add_parser("summarize")
    for command in (collector, aggregator):
        command.add_argument("--sheet", type=Path, required=True)
        command.add_argument("--key", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            if args.sheet.exists() or args.key.exists() or args.sheet.resolve() == args.key.resolve():
                parser.error("Indique dois arquivos de saída novos e distintos.")
            sheet, key = prepare(read(args.before), read(args.after), args.seed)
            write(args.sheet, sheet)
            write(args.key, key)
        else:
            print(json.dumps(summarize(read(args.sheet), read(args.key)), indent=2, ensure_ascii=False))
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
