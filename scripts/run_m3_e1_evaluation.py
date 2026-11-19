"""Run the frozen, provisional M3-E1 lexical-retrieval evaluation."""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

from aiml24.retrieval.prototype import retrieve

FIXTURE = Path(__file__).parents[1] / "tests" / "fixtures" / "m3_e1_evaluation_queries.json"


def percentile(values: list[int], fraction: float) -> int:
    """Return the nearest-rank percentile, avoiding a third-party dependency."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


def evaluate(candidate: str) -> dict[str, object]:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    judged = [query for query in fixture["queries"] if query["relevant_ids"]]
    per_category: dict[str, list[bool]] = defaultdict(list)
    rows: list[dict[str, object]] = []
    latencies: list[int] = []
    recall_one = recall_three = reciprocal_rank = precision_three = 0.0
    no_result_correct = 0
    for query in fixture["queries"]:
        _, hits, latency_ns = retrieve(query["query"], candidate, 3)
        returned = [hit.passage_id for hit in hits]
        relevant = set(query["relevant_ids"])
        latencies.append(latency_ns)
        if relevant:
            first_rank = next(
                (index + 1 for index, item in enumerate(returned) if item in relevant), None
            )
            recall_one += float(first_rank == 1)
            recall_three += float(first_rank is not None)
            reciprocal_rank += 0.0 if first_rank is None else 1 / first_rank
            precision_three += len(set(returned) & relevant) / 3
            per_category[query["category"]].append(first_rank == 1)
        else:
            no_result_correct += int(not returned)
        rows.append(
            {
                "id": query["id"],
                "category": query["category"],
                "query": query["query"],
                "expected_ids": query["relevant_ids"],
                "returned_ids": returned,
                "latency_ns": latency_ns,
            }
        )
    count = len(judged)
    return {
        "candidate": candidate,
        "query_count": len(rows),
        "judged_query_count": count,
        "recall_at_1": recall_one / count,
        "recall_at_3": recall_three / count,
        "precision_at_3": precision_three / count,
        "mrr": reciprocal_rank / count,
        "no_relevant_correct": f"{no_result_correct}/2",
        "latency_ns": {"p50": median(latencies), "p95": percentile(latencies, 0.95)},
        "per_category_recall_at_1": {
            key: f"{sum(values)}/{len(values)}" for key, values in per_category.items()
        },
        "rows": rows,
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps([evaluate("A"), evaluate("B")], ensure_ascii=False, indent=2))
