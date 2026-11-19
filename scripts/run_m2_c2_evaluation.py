"""Evaluate the frozen M2-C2 literal extractor against provisional adversarial cases."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from aiml24.claim_processing.entity_qualifier_extraction import extract_literal_fields
from aiml24.contracts.models import RawInput

FIXTURE = Path(__file__).parents[1] / "tests" / "fixtures" / "m2_c2_adversarial_cases.json"


def _expected_spans(text: str, annotations: list[list[object]]) -> list[dict[str, object]]:
    spans: list[dict[str, object]] = []
    for field, literal, occurrence in annotations:
        start = -1
        for _ in range(int(occurrence) + 1):
            start = text.find(str(literal), start + 1)
        spans.append(
            {
                "field": field,
                "text": literal,
                "start_char": start,
                "end_char": start + len(str(literal)),
            }
        )
    return spans


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    arguments = parser.parse_args()
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    rows: list[dict[str, object]] = []
    category_counts: dict[str, Counter[str]] = defaultdict(Counter)
    total_expected = total_actual = total_true_positive = 0
    for case in fixture["cases"]:
        text = case["text"]
        raw = RawInput(text=text, received_at=datetime.now(UTC))
        result = extract_literal_fields(raw)
        expected = _expected_spans(text, case["expected"])
        actual = [span.__dict__ for span in result.fields]
        expected_counter = Counter(
            (item["field"], item["text"], item["start_char"], item["end_char"]) for item in expected
        )
        actual_counter = Counter(
            (item["field"], item["text"], item["start_char"], item["end_char"]) for item in actual
        )
        true_positive = sum((expected_counter & actual_counter).values())
        missing = list((expected_counter - actual_counter).elements())
        unexpected = list((actual_counter - expected_counter).elements())
        metrics = category_counts[case["category"]]
        metrics.update(
            expected=len(expected), actual=len(actual), true_positive=true_positive, cases=1
        )
        metrics["exact_cases"] += int(not missing and not unexpected)
        total_expected += len(expected)
        total_actual += len(actual)
        total_true_positive += true_positive
        rows.append(
            {
                "id": case["id"],
                "category": case["category"],
                "raw_preserved": result.raw_statement == text,
                "offset_invariant": all(
                    text[item["start_char"] : item["end_char"]] == item["text"] for item in actual
                ),
                "expected": expected,
                "actual": actual,
                "missing": missing,
                "unexpected": unexpected,
                "unsupported_semantic_interpretation": (
                    "Literal spans do not establish scope, eligibility, truth, or entity identity."
                ),
            }
        )
    summary_categories = {
        category: {
            "exact_cases": metrics["exact_cases"],
            "cases": metrics["cases"],
            "precision": metrics["true_positive"] / metrics["actual"] if metrics["actual"] else 1.0,
            "recall": metrics["true_positive"] / metrics["expected"]
            if metrics["expected"]
            else 1.0,
        }
        for category, metrics in category_counts.items()
    }
    output: dict[str, object] = {
        "provenance": fixture["provenance"],
        "count": len(rows),
        "raw_preserved": all(row["raw_preserved"] for row in rows),
        "offset_invariant": all(row["offset_invariant"] for row in rows),
        "exact_cases": sum(not row["missing"] and not row["unexpected"] for row in rows),
        "precision": total_true_positive / total_actual if total_actual else 1.0,
        "recall": total_true_positive / total_expected if total_expected else 1.0,
        "by_category": summary_categories,
        "failure_ids": [row["id"] for row in rows if row["missing"] or row["unexpected"]],
    }
    if arguments.details:
        output["rows"] = rows
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
