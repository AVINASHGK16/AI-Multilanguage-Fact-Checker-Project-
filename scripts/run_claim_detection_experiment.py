"""Run the deterministic M2-B candidates against provisional multilingual cases."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from aiml24.claim_processing.claim_detection import detect_candidate_a, detect_candidate_b
from aiml24.contracts.models import RawInput

FIXTURE = Path(__file__).parents[1] / "tests" / "fixtures" / "claim_detection_cases.json"


def main() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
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
        results[name] = {
            "correct": sum(row["expected"] == row["actual"] for row in rows),
            "count": len(rows),
            "rows": rows,
        }
    print(json.dumps({"provenance": fixture["provenance"], "results": results}, ensure_ascii=False))


if __name__ == "__main__":
    main()
