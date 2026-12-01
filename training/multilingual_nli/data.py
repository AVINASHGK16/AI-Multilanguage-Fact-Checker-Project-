"""Validated local NLI experiment records; no generated labels or implicit split assignment."""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

LABELS = ("entailment", "neutral", "contradiction")
LANGUAGES = ("en", "hi", "kn")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_model_snapshot(model: Path, manifest: Path) -> None:
    """Compare local model files with recorded M5-E1 SHA-256; never download."""
    record = json.loads(manifest.read_text(encoding="utf-8"))
    hashes = record.get("sha256")
    if not isinstance(hashes, dict) or not hashes:
        raise ValueError("Pinned model checksum manifest is missing")
    required = {
        "config.json",
        "model.safetensors",
        "spm.model",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
    }
    if set(hashes) != required:
        raise ValueError("Pinned model manifest does not list the expected seven artifacts")
    for name in sorted(required):
        expected = hashes[name]
        artifact = model / name
        if not isinstance(expected, str) or len(expected) != 64 or not artifact.is_file():
            raise ValueError(f"Missing or malformed model artifact: {name}")
        if sha256(artifact) != expected:
            raise ValueError(f"Model artifact SHA-256 mismatch: {name}")


def read_records(path: Path, split: str) -> list[dict[str, str]]:
    """Fail closed for missing labels, missing review state and wrong split."""
    records: list[dict[str, str]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        row: Any = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError(f"Line {line_number}: expected a JSON object")
        fields = ("id", "language", "premise", "hypothesis", "label", "family_id", "split")
        if any(not isinstance(row.get(field), str) or not row[field].strip() for field in fields):
            raise ValueError(f"Line {line_number}: missing nonempty record fields")
        if row["language"] not in LANGUAGES or row["label"] not in LABELS:
            raise ValueError(f"Line {line_number}: unsupported language or NLI label")
        if row["split"] != split:
            raise ValueError(f"Line {line_number}: incorrect split {row['split']!r}")
        if row["id"] in seen:
            raise ValueError(f"Line {line_number}: duplicate record ID")
        if row.get("review_status") != "accepted" and row.get("dataset_type") != "translated_pilot":
            raise ValueError(f"Line {line_number}: review not accepted or pilot type not declared")
        seen.add(row["id"])
        records.append(
            {
                **{key: str(row[key]) for key in fields},
                "dataset_type": str(row.get("dataset_type", "reviewed")),
                "review_status": str(row.get("review_status", "")),
            }
        )
    if not records:
        raise ValueError(f"No records in {path}")
    return records


def validate_disjoint(train: list[dict[str, str]], validation: list[dict[str, str]]) -> None:
    families_train = {row["family_id"] for row in train}
    families_validation = {row["family_id"] for row in validation}
    if families_train & families_validation:
        raise ValueError("Family IDs overlap between training and validation")
    pairs_train = {_normalized_pair(row["premise"], row["hypothesis"]) for row in train}
    pairs_validation = {_normalized_pair(row["premise"], row["hypothesis"]) for row in validation}
    if pairs_train & pairs_validation:
        raise ValueError("Identical premise/hypothesis pairs cross splits")
    if {row["id"] for row in train} & {row["id"] for row in validation}:
        raise ValueError("Record IDs overlap between splits")


FROZEN_M5_E2_SHA256 = "f187046e4305515bb3f5f471998f3c6df3e0d220162b973613cdbbf34326a070"


def _normalized_pair(premise: str, hypothesis: str) -> tuple[str, str]:
    def normalize(value: str) -> str:
        return " ".join(unicodedata.normalize("NFKC", value).casefold().split())

    return normalize(premise), normalize(hypothesis)


def validate_frozen_separation(
    train: list[dict[str, str]],
    validation: list[dict[str, str]],
    frozen_path: Path,
    *,
    expected_sha256: str = FROZEN_M5_E2_SHA256,
    expected_count: int = 900,
) -> None:
    """Reject known overlap; passing does not prove translated-family independence."""
    if not frozen_path.is_file() or sha256(frozen_path) != expected_sha256:
        raise ValueError("Frozen M5-E2 fixture missing or SHA-256 mismatch")
    rows = [
        json.loads(line)
        for line in frozen_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(rows) != expected_count:
        raise ValueError("Frozen M5-E2 fixture has an unexpected record count")
    ids: set[str] = set()
    groups: set[str] = set()
    pairs: set[tuple[str, str]] = set()
    for row in rows:
        if not isinstance(row, dict) or any(
            not isinstance(row.get(key), str) or not row[key].strip()
            for key in ("id", "source_group_id", "exact_evidence_passage", "original_claim")
        ):
            raise ValueError("Frozen M5-E2 record lacks required identity or text")
        if row["id"] in ids:
            raise ValueError("Frozen M5-E2 contains duplicate record IDs")
        ids.add(row["id"])
        groups.add(row["source_group_id"])
        pairs.add(_normalized_pair(row["exact_evidence_passage"], row["original_claim"]))
    for row in train + validation:
        if row["id"] in ids or row["family_id"] in groups:
            raise ValueError("Training or validation identity overlaps frozen test")
        if _normalized_pair(row["premise"], row["hypothesis"]) in pairs:
            raise ValueError("Training or validation text overlaps frozen test")


def require_verified_provenance() -> None:
    """Training is disabled until independent source-family and rights review is implemented."""
    raise ValueError(
        "Training blocked: independently verified source-family mapping, dataset rights, "
        "and approved English data are not yet established"
    )


def classification_metrics(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Transparent per-language classification diagnostics, not fact-checking accuracy."""
    if not rows:
        raise ValueError("Cannot report metrics on an empty set")
    confusion = [[0] * len(LABELS) for _ in LABELS]
    for row in rows:
        if row.get("label") not in LABELS or row.get("prediction") not in LABELS:
            raise ValueError("Unknown gold or predicted NLI label")
        confusion[LABELS.index(row["label"])][LABELS.index(row["prediction"])] += 1
    f1_values: list[float] = []
    recall_values: list[float] = []
    for index in range(len(LABELS)):
        tp = confusion[index][index]
        fn = sum(confusion[index]) - tp
        fp = sum(confusion[r][index] for r in range(len(LABELS))) - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1_values.append(
            2 * precision * recall / (precision + recall) if precision + recall else 0.0
        )
        recall_values.append(recall)
    return {
        "count": len(rows),
        "accuracy": sum(confusion[i][i] for i in range(3)) / len(rows),
        "macro_f1": sum(f1_values) / len(f1_values),
        "neutral_recall": recall_values[1],
        "contradiction_recall": recall_values[2],
        "labels": list(LABELS),
        "confusion_gold_rows_prediction_columns": confusion,
        "counts_by_language": dict(Counter(row["language"] for row in rows)),
    }
