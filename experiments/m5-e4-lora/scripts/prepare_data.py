"""Prepare a conservative IndicXNLI LoRA pilot. No frozen-test examples are used.

Pairing at the same translated row position is a PROXY (not a verified original
source-family identifier). The unresolved provenance risk requires acknowledgement.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import random
import re
import unicodedata
from typing import Any

from download_data import REVISION, REPO, digest

LABEL_TO_ID = {"entailment": 0, "neutral": 1, "contradiction": 2}
FROZEN_SHA256 = "f187046e4305515bb3f5f471998f3c6df3e0d220162b973613cdbbf34326a070"


def canonical(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip().casefold()


def pair_hash(premise: str, hypothesis: str) -> str:
    return sha256(
        json.dumps([canonical(premise), canonical(hypothesis)], ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def label_int(value: Any) -> int:
    if type(value) is int and value in (0, 1, 2):
        return value
    if isinstance(value, str) and value.strip().lower() in LABEL_TO_ID:
        return LABEL_TO_ID[value.strip().lower()]
    raise ValueError(
        f"Unrecognized label {value!r}; expected 0/1/2 or entailment/neutral/contradiction"
    )


def parse_pair(row: dict[str, Any], *, reference: bool = False) -> tuple[str, str, int | None]:
    premise = row.get("premise", row.get("sentence1", row.get("exact_evidence_passage")))
    hypothesis = row.get("hypothesis", row.get("sentence2", row.get("original_claim")))
    if (
        not isinstance(premise, str)
        or not premise.strip()
        or not isinstance(hypothesis, str)
        or not hypothesis.strip()
    ):
        raise ValueError("Missing or empty premise/hypothesis in dataset or benchmark")
    value = row.get("label", row.get("gold_label", row.get("expected")))
    if value is None and reference:
        return premise, hypothesis, None
    return premise, hypothesis, label_int(value)


def read_source(path: Path, *, split: str, min_rows: int = 1) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if set(data) != {split}:
            raise ValueError(f"Expected only the {split!r} split in {path}")
        data = data[split]
    if not isinstance(data, list) or len(data) < min_rows:
        raise ValueError(f"Expected JSON array of at least {min_rows} examples in {path}")
    for i, item in enumerate(data):
        if not isinstance(item, dict):
            raise ValueError(f"Expected object at row {i} in {path}")
        parse_pair(item)
    return data


def read_frozen(
    path: Path, expected_sha: str = FROZEN_SHA256
) -> tuple[set[str], set[str], set[str]]:
    if digest(path) != expected_sha:
        raise ValueError(
            "Frozen M5-E2 fixture checksum mismatch. Do not train or modify the benchmark."
        )
    hashes: set[str] = set()
    families: set[str] = set()
    premises: set[str] = set()
    total = 0
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError("Frozen benchmark has nonobject row")
            prem, hyp, _ = parse_pair(row, reference=True)
            hashes.add(pair_hash(prem, hyp))
            premises.add(canonical(prem))
            for key in (
                "pairID",
                "pair_id",
                "source_pair_id",
                "source_family_id",
                "source_group_id",
                "original_pair_id",
            ):
                if row.get(key) is not None:
                    families.add(str(row[key]))
            total += 1
    if total != 900:
        raise ValueError(f"Expected exactly 900 frozen M5-E2 records, received {total}")
    return hashes, families, premises


def positions_with_premises(raw: dict[str, list[dict[str, Any]]], premises: set[str]) -> set[int]:
    """Exclude both translations if either translation shares held-out evidence."""
    if not premises:
        return set()
    return {
        i
        for rows in raw.values()
        for i, row in enumerate(rows)
        if canonical(parse_pair(row)[0]) in premises
    }


def group_samples(
    rows: list[dict[str, Any]], n: int, rng: random.Random, banned: set[int]
) -> list[int]:
    per_label: dict[int, list[int]] = defaultdict(list)
    for i, row in enumerate(rows):
        if i not in banned:
            _, _, label = parse_pair(row)
            assert label is not None
            per_label[label].append(i)
    target = [n // 3 + (1 if c < n % 3 else 0) for c in range(3)]
    selected: list[int] = []
    for label, count in enumerate(target):
        choices = per_label[label]
        if len(choices) < count:
            raise ValueError(f"Not enough available class {label} rows for requested count {count}")
        selected.extend(rng.sample(choices, count))
    return sorted(selected)


def make_records(
    raw: dict[str, list[dict[str, Any]]], indices: list[int], split: str, src_revision: str
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for i in indices:
        for language in ("kn", "hi"):
            premise, hypothesis, label = parse_pair(raw[language][i])
            result.append(
                {
                    "id": f"indicxnli-forward-train-{language}-{i}",
                    "language": language,
                    "premise": premise,
                    "hypothesis": hypothesis,
                    "label": label,
                    "source_dataset": REPO,
                    "source_revision": src_revision,
                    "source_file": f"forward/train/xnli_{language}.json",
                    "original_row_index": i,
                    "source_family_proxy": f"train-position-proxy-{i}",
                    "source_family_proxy_verified": False,
                    "split": split,
                }
            )
    return result


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def prepare(
    raw_dir: Path,
    frozen: Path,
    out: Path,
    config: dict[str, Any],
    *,
    allow_unresolved: bool = False,
    small_fixture: bool = False,
    frozen_expected_sha: str = FROZEN_SHA256,
) -> dict[str, Any]:
    if not allow_unresolved:
        raise ValueError(
            "IndicXNLI lacks verified original cross-language source-family IDs. "
            "Use --acknowledge-unresolved-source-family-risk for a research PILOT only."
        )
    languages = ("kn", "hi")
    src_files = {lang: raw_dir / f"forward/train/xnli_{lang}.json" for lang in languages}
    dev_files = {lang: raw_dir / f"forward/dev/xnli_{lang}.json" for lang in languages}
    # Only run after the official downloader produced a pinned revision manifest.
    if not small_fixture:
        download_manifest = json.loads(
            (raw_dir / "download_manifest.json").read_text(encoding="utf-8")
        )
        if (
            download_manifest.get("repository") != REPO
            or download_manifest.get("revision") != REVISION
        ):
            raise ValueError("Official source revision did not match the pinned dataset revision")
        for name, info in download_manifest.get("files", {}).items():
            path = raw_dir / name
            if not path.is_file() or digest(path) != info["sha256"]:
                raise ValueError(f"Downloaded file missing or altered: {name}")
        for path in list(src_files.values()) + list(dev_files.values()):
            if (
                not path.is_file()
                or path.relative_to(raw_dir).as_posix() not in download_manifest["files"]
            ):
                raise ValueError(f"Missing verified official source file {path}")
    raw = {
        lang: read_source(path, split="train", min_rows=1 if small_fixture else 300000)
        for lang, path in src_files.items()
    }
    dev = {
        lang: read_source(path, split="validation", min_rows=1 if small_fixture else 2000)
        for lang, path in dev_files.items()
    }
    if len(raw["kn"]) != len(raw["hi"]) or len(dev["kn"]) != len(dev["hi"]):
        raise ValueError(
            "Kannada and Hindi source counts differ: translated row alignment not usable"
        )
    for segment in (raw, dev):
        for i in range(len(segment["kn"])):
            if parse_pair(segment["kn"][i])[2] != parse_pair(segment["hi"][i])[2]:
                raise ValueError(
                    f"Cross-language label disagreement at aligned row {i}. Cannot use position proxy."
                )
    frozen_hashes, frozen_families, frozen_premises = (
        (set(), set(), set()) if small_fixture else read_frozen(frozen, frozen_expected_sha)
    )
    n_train = int(config["train_examples_per_language"])
    n_val = int(config["validation_examples_per_language"])
    if n_train <= 0 or n_val <= 0 or n_train + n_val > len(raw["kn"]):
        raise ValueError("Train/validation target counts invalid for verified source")
    rng = random.Random(int(config["seed"]))
    frozen_positions = positions_with_premises(raw, frozen_premises)
    validation_indices = group_samples(raw["kn"], n_val, rng, frozen_positions)
    validation_premises = {
        canonical(parse_pair(rows[i])[0]) for rows in raw.values() for i in validation_indices
    }
    validation_positions = positions_with_premises(raw, validation_premises)
    training_indices = group_samples(
        raw["kn"], n_train, rng, frozen_positions | validation_positions
    )
    seen_pairs = set()

    def accept_position(i):
        keys = {pair_hash(*parse_pair(raw[lang][i])[:2]) for lang in languages}
        if seen_pairs & keys:
            return False
        seen_pairs.update(keys)
        return True

    kept, missing = [], Counter()
    for i in training_indices:
        if accept_position(i):
            kept.append(i)
        else:
            missing[parse_pair(raw["kn"][i])[2]] += 1
    duplicates = sum(missing.values())
    if duplicates:
        excluded = frozen_positions | validation_positions | set(training_indices)
        candidates = [i for i in range(len(raw["kn"])) if i not in excluded]
        rng.shuffle(candidates)
        for i in candidates:
            label = parse_pair(raw["kn"][i])[2]
            if missing[label] and accept_position(i):
                kept.append(i)
                missing[label] -= 1
                if not any(missing.values()):
                    break
    assert len(kept) == n_train
    training_indices = sorted(kept)
    train = make_records(raw, training_indices, "train", config["dataset_revision"])
    valid = make_records(raw, validation_indices, "validation", config["dataset_revision"])
    if {r["source_family_proxy"] for r in train} & {r["source_family_proxy"] for r in valid}:
        raise ValueError("Cross-language train/validation proxy family collision")
    # This confirms surface-form overlaps; it cannot certify translated semantic source independence.
    surface_train = {pair_hash(r["premise"], r["hypothesis"]) for r in train}
    surface_val = {pair_hash(r["premise"], r["hypothesis"]) for r in valid}
    # Same source-group translated variants may have identical text; duplicates
    # spanning different source-position groups are rejected as ambiguous.
    for split_rows in (train, valid):
        hash_to_group: dict[str, str] = {}
        for row in split_rows:
            key = pair_hash(row["premise"], row["hypothesis"])
            group = row["source_family_proxy"]
            previous = hash_to_group.setdefault(key, group)
            if previous != group:
                raise ValueError(
                    "Duplicate normalized pairs across different source groups; adjust sampling"
                )
    if surface_train & surface_val or surface_train & frozen_hashes or surface_val & frozen_hashes:
        raise ValueError(
            "Exact/normalized claim–evidence pairs overlap across train/validation/frozen benchmark"
        )
    training_premises = {canonical(r["premise"]) for r in train}
    selected_validation_premises = {canonical(r["premise"]) for r in valid}
    premise_overlaps = {
        "train_validation": len(training_premises & selected_validation_premises),
        "train_frozen": len(training_premises & frozen_premises),
        "validation_frozen": len(selected_validation_premises & frozen_premises),
    }
    if any(premise_overlaps.values()):
        raise ValueError(f"Normalized premise overlap across splits: {premise_overlaps}")
    if any(str(r["source_family_proxy"]) in frozen_families for r in train + valid):
        raise ValueError(
            "A frozen fixture group ID collides with a pilot proxy; inspect provenance"
        )
    out.mkdir(parents=True, exist_ok=True)
    train_path, val_path = out / "train.jsonl", out / "validation.jsonl"
    _write_jsonl(train_path, train)
    _write_jsonl(val_path, valid)
    manifest = {
        "status": "pilot_prepared_with_unresolved_family_alignment",
        "warning": "Training/dev cross-language family mapping uses row-position proxy, NOT verified original source IDs. "
        "Frozen M5-E2 source-family independence cannot be proven. No publication-grade independence claim.",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_repository": REPO,
        "dataset_revision": config["dataset_revision"],
        "source_training_rows_per_language": len(raw["kn"]),
        "source_development_rows_per_language": len(dev["kn"]),
        "published_dev_used_for_training_or_validation": False,
        "validation_derived_from_disjoint_training_row_positions": True,
        "premise_grouping": {
            "duplicate_training_positions_replaced_with_same_label": duplicates,
            "method": "Exclude both translations of any source row if either normalized premise is held out.",
            "source_positions_excluded_for_frozen_premises": len(frozen_positions),
            "additional_source_positions_sharing_validation_premises": len(
                validation_positions - set(validation_indices)
            ),
            "unique_normalized_premise_overlap_counts": premise_overlaps,
            "unique_normalized_pair_overlap_counts": {
                "train_validation": len(surface_train & surface_val),
                "train_frozen": len(surface_train & frozen_hashes),
                "validation_frozen": len(surface_val & frozen_hashes),
            },
        },
        "raw_file_sha256": {
            name: digest(path)
            for name, path in {
                **{f"train_{x}": y for x, y in src_files.items()},
                **{f"dev_{x}": y for x, y in dev_files.items()},
            }.items()
        },
        "frozen_m5_e2": {
            "path": str(frozen),
            "sha256": frozen_expected_sha,
            "record_count": 900 if not small_fixture else 0,
            "normalized_pair_overlap_count": 0,
            "original_family_alignment_verified": False,
        },
        "splits": {
            "train": {
                "path": "train.jsonl",
                "sha256": digest(train_path),
                "rows": len(train),
                "per_language": dict(Counter(r["language"] for r in train)),
                "per_label": dict(Counter(str(r["label"]) for r in train)),
            },
            "validation": {
                "path": "validation.jsonl",
                "sha256": digest(val_path),
                "rows": len(valid),
                "per_language": dict(Counter(r["language"] for r in valid)),
                "per_label": dict(Counter(str(r["label"]) for r in valid)),
            },
        },
        "pilot_only": True,
        "labels": LABEL_TO_ID,
    }
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--raw-dir", type=Path, default=Path("training_data/raw"))
    p.add_argument(
        "--frozen", type=Path, required=True, help="Read-only copy of actual 900-row M5-E2 fixture"
    )
    p.add_argument("--output", type=Path, default=Path("training_data/prepared"))
    p.add_argument("--config", type=Path, default=Path("config/pilot.json"))
    p.add_argument("--acknowledge-unresolved-source-family-risk", action="store_true")
    a = p.parse_args()
    config = json.loads(a.config.read_text(encoding="utf-8"))
    if config.get("dataset_repo") != REPO or config.get("dataset_revision") != REVISION:
        p.error("Training configuration must use pinned author dataset repo/revision")
    m = prepare(
        a.raw_dir,
        a.frozen,
        a.output,
        config,
        allow_unresolved=a.acknowledge_unresolved_source_family_risk,
    )
    print(
        json.dumps(
            {"status": m["status"], "splits": m["splits"], "warning": m["warning"]}, indent=2
        )
    )


if __name__ == "__main__":
    main()
