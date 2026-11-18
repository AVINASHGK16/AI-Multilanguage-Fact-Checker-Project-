"""Run the deterministic M2-B candidates against provisional multilingual cases."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aiml24.claim_processing.claim_detection import detect_candidate_a, detect_candidate_b
from aiml24.contracts.models import RawInput

FIXTURE_DIRECTORY = Path(__file__).parents[1] / "tests" / "fixtures"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", default="claim_detection_cases.json")
    arguments = parser.parse_args()
    fixture = json.loads((FIXTURE_DIRECTORY / arguments.fixture).read_text(encoding="utf-8"))
    results: dict[str, dict[str, object]] = {}
    for name, detector in {"A": detect_candidate_a, "B": detect_candidate_b}.items():
        rows = []
        for case in fixture["cases"]:
            raw = RawInput(text=case["text"], received_at=datetime.now(UTC))
            result = detector(raw)
            rows.append(
                {
                    "id": case["id"],
                    "expected": case["expected"],
                    "actual": result.classification.value,
                    "latency_ns": result.elapsed_ns,
                }
            )
        confusion: dict[str, Counter[str]] = defaultdict(Counter)
        category_results: dict[str, dict[str, int]] = {}
        for case, row in zip(fixture["cases"], rows, strict=True):
            confusion[str(row["expected"])][str(row["actual"])] += 1
            category = str(case.get("category", "in_sample"))
            metrics = category_results.setdefault(category, {"correct": 0, "count": 0})
            metrics["correct"] += int(row["expected"] == row["actual"])
            metrics["count"] += 1
        results[name] = {
            "correct": sum(row["expected"] == row["actual"] for row in rows),
            "count": len(rows),
            "confusion": {expected: dict(actual) for expected, actual in confusion.items()},
            "by_category": category_results,
            "incorrect_ids": [row["id"] for row in rows if row["expected"] != row["actual"]],
            "rows": rows,
        }
    print(json.dumps({"provenance": fixture["provenance"], "results": results}, ensure_ascii=False))


if __name__ == "__main__":
    main()
