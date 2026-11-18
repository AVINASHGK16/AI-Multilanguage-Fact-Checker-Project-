"""Run isolated M1-E2 script/language candidates against checked-in reference annotations."""

from __future__ import annotations

import json
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.language_identification import (
    detect_scripts_candidate_a,
    identify_fasttext_candidate_b,
    identify_script_aware_candidate_c,
)

FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures" / "language_identification_cases.json"
RUNS_PER_CASE = 200


def main() -> None:
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    print(
        "id,candidate,available,median_us,peak_python_kib,script_span_exact,"
        "language_span_exact,uncertain"
    )
    for case in cases:
        raw = RawInput(text=case["text"], received_at=datetime.now(UTC))
        for candidate, call in (
            ("A", lambda: detect_scripts_candidate_a(raw)),
            ("B", lambda: identify_fasttext_candidate_b(raw)),
            ("C", lambda: identify_script_aware_candidate_c(raw)),
        ):
            results = [call() for _ in range(RUNS_PER_CASE)]
            result = results[-1]
            tracemalloc.start()
            call()
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            expected_scripts = [(start, end, script) for start, end, script in case["script_spans"]]
            actual_scripts = [
                (span.start_char, span.end_char, span.script.value) for span in result.script_spans
            ]
            expected_languages = [
                (start, end, language) for start, end, language in case["language_spans"]
            ]
            actual_languages = [
                (span.start_char, span.end_char, span.language.value if span.language else None)
                for span in result.language_spans
            ]
            print(
                f"{case['id']},{candidate},{result.available},"
                f"{median(item.elapsed_ns for item in results) / 1_000:.2f},"
                f"{peak_bytes / 1024:.2f},"
                f"{actual_scripts == expected_scripts},{actual_languages == expected_languages},"
                f"{result.uncertain}"
            )


if __name__ == "__main__":
    main()
