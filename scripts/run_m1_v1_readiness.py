"""Run the existing M1 pipeline against the provisional M1-V1 readiness corpus."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns

from aiml24.contracts.models import LanguageCode, RawInput
from aiml24.input_understanding.fasttext_adapter import FastTextLanguageIdentifier
from aiml24.input_understanding.language_identification import detect_script_spans
from aiml24.input_understanding.normalization import normalize_candidate_a, normalize_candidate_b

FIXTURE = Path(__file__).parents[1] / "tests" / "fixtures" / "m1_v1_readiness_cases.json"
MODEL = Path(".aiml24") / "models" / "lid.176.ftz"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Emit aggregate metrics without the per-case records.",
    )
    parser.add_argument(
        "--case",
        action="append",
        default=[],
        help="Emit only the named case record; may be repeated.",
    )
    arguments = parser.parse_args()
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    identifier = FastTextLanguageIdentifier(MODEL)
    # Warm the lazy model cache outside the per-input latency measurements.
    # This is an inference-only invocation; it is not included in agreement metrics.
    warmup_input = RawInput(text="warmup", received_at=datetime.now(UTC))
    load_started = perf_counter_ns()
    identifier.identify(warmup_input)
    model_load_ns = perf_counter_ns() - load_started
    rows: list[dict[str, object]] = []
    for case in fixture["cases"]:
        raw = RawInput(text=case["text"], received_at=datetime.now(UTC))
        fasttext = identifier.identify(raw)
        baseline = normalize_candidate_a(raw)
        language = (
            LanguageCode(case["expected"])
            if case["expected"] in {"kn", "hi", "en"}
            else LanguageCode.UNKNOWN
        )
        indic = normalize_candidate_b(raw, language)
        rows.append(
            {
                "id": case["id"],
                "category": case["category"],
                "expected": case["expected"],
                "actual": fasttext.dominant_language,
                "scores": [(item.language, item.score) for item in fasttext.candidates],
                "uncertain": fasttext.uncertain,
                "uncertainty_reasons": fasttext.uncertainty_reasons,
                "scripts": [
                    (span.script.value, span.start_char, span.end_char)
                    for span in detect_script_spans(raw.text)
                ],
                "raw_preserved": raw.text
                == baseline.normalized.raw_text
                == indic.normalized.raw_text,
                "normalized_a": baseline.normalized.normalized_text,
                "a_records": [record.operation for record in baseline.records],
                "indic_supported": indic.supported,
                "indic_records": [record.operation for record in indic.records],
                "latency_ns": fasttext.inference_latency_ns,
            }
        )
    total = len(rows)
    correct = sum(row["expected"] == row["actual"] for row in rows)
    latencies = [int(row["latency_ns"]) for row in rows]
    by_category: dict[str, dict[str, int]] = {}
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        category = str(row["category"])
        metrics = by_category.setdefault(category, {"count": 0, "correct": 0})
        metrics["count"] += 1
        metrics["correct"] += int(row["expected"] == row["actual"])
        confusion[str(row["expected"])][str(row["actual"])] += 1

    incorrect_high_confidence = [
        row["id"]
        for row in rows
        if row["expected"] != row["actual"] and row["scores"] and row["scores"][0][1] >= 0.60
    ]
    romanized = [row for row in rows if str(row["category"]).startswith("romanized_")]
    summary: dict[str, object] = {
        "provenance": fixture["provenance"],
        "model_path": str(MODEL),
        "model_size_bytes": MODEL.stat().st_size,
        "model_load_ms_including_first_inference": model_load_ns / 1_000_000,
        "count": total,
        "agreement": {"correct": correct, "count": total, "percent": (100 * correct / total)},
        "by_category": by_category,
        "confusion": {expected: dict(actuals) for expected, actuals in confusion.items()},
        "romanized": {
            "correct": sum(row["expected"] == row["actual"] for row in romanized),
            "count": len(romanized),
            "failed_ids": [row["id"] for row in romanized if row["expected"] != row["actual"]],
        },
        "false_high_confidence_ids": incorrect_high_confidence,
        "uncertain_count": sum(bool(row["uncertain"]) for row in rows),
        "raw_preserved": {"count": sum(bool(row["raw_preserved"]) for row in rows), "total": total},
        "baseline_changed_ids": [
            row["id"]
            for row in rows
            if row["normalized_a"] != fixture["cases"][rows.index(row)]["text"]
        ],
        "indic_supported": {
            "count": sum(bool(row["indic_supported"]) for row in rows),
            "total": total,
        },
        "latency_us": {
            "p50": median(latencies) / 1_000,
            "p95": quantiles(latencies, n=20)[18] / 1_000,
        },
        "rows": rows,
    }
    if arguments.summary_only:
        del summary["rows"]
    elif arguments.case:
        requested = set(arguments.case)
        summary["rows"] = [row for row in rows if row["id"] in requested]
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
