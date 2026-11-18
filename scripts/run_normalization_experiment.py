"""Run M1-E1 candidates against the checked-in multilingual normalization fixtures."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from aiml24.contracts.models import LanguageCode, RawInput
from aiml24.input_understanding.normalization import normalize_candidate_a, normalize_candidate_b

FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures" / "normalization_cases.json"
RUNS_PER_CASE = 200


def main() -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    print("id,candidate,supported,median_us,changed_chars,output_changed,unsupported_reason")
    for case in cases:
        raw = RawInput(text=case["text"], received_at=datetime.now(UTC))
        language = LanguageCode(case["language"])
        for candidate, call in (
            ("A", lambda: normalize_candidate_a(raw)),
            ("B", lambda: normalize_candidate_b(raw, language)),
        ):
            results = [call() for _ in range(RUNS_PER_CASE)]
            result = results[-1]
            median_us = median(item.elapsed_ns for item in results) / 1_000
            changed_chars = sum(record.affected_character_count for record in result.records)
            output_changed = result.normalized.normalized_text != raw.text
            reason = result.unsupported_reason or ""
            print(
                f"{case['id']},{candidate},{result.supported},{median_us:.2f},"
                f"{changed_chars},{output_changed},{reason}"
            )


if __name__ == "__main__":
    main()
