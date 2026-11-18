"""Measure M1-E3 on checked-in handcrafted cases; never downloads a model."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from aiml24.contracts.models import RawInput
from aiml24.input_understanding.fasttext_adapter import FastTextLanguageIdentifier

FIXTURES = Path(__file__).parents[1] / "tests" / "fixtures" / "fasttext_evaluation_cases.json"
RUNS_PER_CASE = 200


def _working_set_bytes() -> int | None:
    """Return this Windows process working set, or no value where the API is unavailable."""

    if os.name != "nt":
        return None

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("page_fault_count", ctypes.c_ulong),
            ("peak_working_set_size", ctypes.c_size_t),
            ("working_set_size", ctypes.c_size_t),
            ("quota_peak_paged_pool_usage", ctypes.c_size_t),
            ("quota_paged_pool_usage", ctypes.c_size_t),
            ("quota_peak_non_paged_pool_usage", ctypes.c_size_t),
            ("quota_non_paged_pool_usage", ctypes.c_size_t),
            ("pagefile_usage", ctypes.c_size_t),
            ("peak_pagefile_usage", ctypes.c_size_t),
            ("private_usage", ctypes.c_size_t),
        ]

    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    success = ctypes.windll.psapi.GetProcessMemoryInfo(  # type: ignore[attr-defined]
        ctypes.windll.kernel32.GetCurrentProcess(),  # type: ignore[attr-defined]
        ctypes.byref(counters),
        counters.cb,
    )
    return int(counters.working_set_size) if success else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    identifier = FastTextLanguageIdentifier(args.model)
    cases = json.loads(FIXTURES.read_text(encoding="utf-8"))
    before_load = _working_set_bytes()
    identifier.identify(RawInput(text=cases[0]["text"], received_at=datetime.now(UTC)))
    after_load = _working_set_bytes()
    correct = 0
    print(
        "id,expected,predicted,top_score,uncertain,code_mixed,code_mixing_status,"
        "median_us,peak_python_kib"
    )
    for case in cases:
        raw = RawInput(text=case["text"], received_at=datetime.now(UTC))
        results = [identifier.identify(raw) for _ in range(RUNS_PER_CASE)]
        result = results[-1]
        tracemalloc.start()
        identifier.identify(raw)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        correct += result.dominant_language == case["expected_dominant"]
        top_score = result.candidates[0].score if result.candidates else 0.0
        print(
            f"{case['id']},{case['expected_dominant']},{result.dominant_language},{top_score:.4f},"
            f"{result.uncertain},{result.is_code_mixed},{result.code_mixing_status},"
            f"{median(item.inference_latency_ns for item in results) / 1_000:.2f},"
            f"{peak_bytes / 1024:.2f}"
        )
    print(f"handcrafted exact-match agreement: {correct}/{len(cases)}")
    if before_load is not None and after_load is not None:
        print(f"model-load working-set delta KiB: {(after_load - before_load) / 1024:.2f}")


if __name__ == "__main__":
    main()
