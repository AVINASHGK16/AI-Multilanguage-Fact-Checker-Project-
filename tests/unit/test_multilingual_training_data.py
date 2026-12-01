"""Offline validation of multilingual NLI training/evaluation plumbing."""

import hashlib
import json

import pytest

from training.multilingual_nli.data import (
    LABELS,
    classification_metrics,
    read_records,
    sha256,
    validate_disjoint,
    verify_model_snapshot,
)


def record(
    identifier: str,
    language: str,
    split: str,
    family: str,
    label: str = "entailment",
) -> dict[str, str]:
    return {
        "id": identifier,
        "language": language,
        "premise": "NMMSS scheme provides ₹12,000.",
        "hypothesis": "NMMSS ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ₹12,000 ನೀಡುತ್ತದೆ." if language == "kn" else "NMMSS amount",
        "label": label,
        "family_id": family,
        "split": split,
        "review_status": "accepted",
    }


def write(path, records):
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in records) + "\n",
        encoding="utf-8",
    )


def test_read_all_three_languages_preserves_unicode_and_hash(tmp_path):
    path = tmp_path / "dev.jsonl"
    rows = [
        record(f"case-{i}", code, "validation", f"family-{i}")
        for i, code in enumerate(("en", "hi", "kn"))
    ]
    write(path, rows)
    actual = read_records(path, "validation")
    assert [r["language"] for r in actual] == ["en", "hi", "kn"]
    assert "ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ" in actual[2]["hypothesis"]
    assert len(sha256(path)) == 64


@pytest.mark.parametrize(
    "change",
    [
        {"language": "fr"},
        {"label": "true"},
        {"premise": ""},
        {"family_id": ""},
        {"review_status": "pending"},
        {"split": "test"},
    ],
)
def test_invalid_or_unreviewed_records_fail_closed(tmp_path, change):
    path = tmp_path / "validation.jsonl"
    write(path, [{**record("id1", "hi", "validation", "family"), **change}])
    with pytest.raises(ValueError):
        read_records(path, "validation")


def test_duplicate_ids_are_blocked(tmp_path):
    path = tmp_path / "train.jsonl"
    row = record("same", "en", "train", "a")
    write(path, [row, {**row, "family_id": "b"}])
    with pytest.raises(ValueError, match="duplicate"):
        read_records(path, "train")


def test_translated_pilot_requires_explicit_type(tmp_path):
    path = tmp_path / "train.jsonl"
    row = record("pilot", "kn", "train", "fam")
    row.pop("review_status")
    row["dataset_type"] = "translated_pilot"
    write(path, [row])
    assert read_records(path, "train")[0]["dataset_type"] == "translated_pilot"


def test_cross_split_source_family_and_pair_leakage_rejected(tmp_path):
    train_path = tmp_path / "train.jsonl"
    validation_path = tmp_path / "validation.jsonl"
    train = record("train", "en", "train", "same-family")
    write(train_path, [train])
    write(validation_path, [record("val", "hi", "validation", "same-family")])
    with pytest.raises(ValueError, match="Family"):
        validate_disjoint(
            read_records(train_path, "train"), read_records(validation_path, "validation")
        )
    write(validation_path, [record("val", "en", "validation", "other-family")])
    with pytest.raises(ValueError, match="Identical"):
        validate_disjoint(
            read_records(train_path, "train"), read_records(validation_path, "validation")
        )


def test_per_language_metrics_are_computed_from_predictions_only():
    rows = [
        {**record("a", "en", "test", "one", "entailment"), "prediction": "entailment"},
        {**record("b", "hi", "test", "two", "neutral"), "prediction": "contradiction"},
        {**record("c", "kn", "test", "three", "contradiction"), "prediction": "contradiction"},
    ]
    result = classification_metrics(rows)
    assert result["labels"] == list(LABELS)
    assert result["count"] == 3
    assert result["accuracy"] == pytest.approx(2 / 3)
    assert result["neutral_recall"] == 0
    assert result["contradiction_recall"] == 1
    assert result["counts_by_language"] == {"en": 1, "hi": 1, "kn": 1}
    assert result["confusion_gold_rows_prediction_columns"][1][2] == 1


def test_empty_and_unknown_predictions_are_rejected():
    with pytest.raises(ValueError):
        classification_metrics([])
    with pytest.raises(ValueError):
        classification_metrics([{"label": "entailment", "prediction": "unknown", "language": "hi"}])


def test_model_snapshot_hashes_are_validated_and_tampering_fails(tmp_path):
    artifacts = (
        "config.json",
        "model.safetensors",
        "spm.model",
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
    )
    model = tmp_path / "model"
    model.mkdir()
    hashes = {}
    for name in artifacts:
        data = ("test-only-" + name).encode("utf-8")
        (model / name).write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    manifest = tmp_path / "checksums.json"
    manifest.write_text(json.dumps({"sha256": hashes}), encoding="utf-8")
    verify_model_snapshot(model, manifest)
    (model / "model.safetensors").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        verify_model_snapshot(model, manifest)
    (model / "model.safetensors").unlink()
    with pytest.raises(ValueError, match="Missing"):
        verify_model_snapshot(model, manifest)


def test_frozen_separation_rejects_tampered_and_known_overlaps(tmp_path):
    from training.multilingual_nli.data import validate_frozen_separation

    fixture = tmp_path / "frozen.jsonl"
    fixture.write_text(
        json.dumps(
            {
                "id": "frozen-id",
                "source_group_id": "frozen-family",
                "exact_evidence_passage": "Ａ   claim",
                "original_claim": "Hypothesis",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    digest = sha256(fixture)
    train = record("train", "en", "train", "train-family")
    validation = record("validation", "hi", "validation", "validation-family")
    validate_frozen_separation(
        [train], [validation], fixture, expected_sha256=digest, expected_count=1
    )
    for changed in (
        {**train, "id": "frozen-id"},
        {**train, "family_id": "frozen-family"},
        {**train, "premise": "a claim", "hypothesis": " HYPOTHESIS "},
    ):
        with pytest.raises(ValueError, match="overlaps frozen test"):
            validate_frozen_separation(
                [changed], [validation], fixture, expected_sha256=digest, expected_count=1
            )
    with pytest.raises(ValueError, match="SHA-256"):
        validate_frozen_separation(
            [train], [validation], fixture, expected_sha256="0" * 64, expected_count=1
        )
    with pytest.raises(ValueError, match="record count"):
        validate_frozen_separation(
            [train], [validation], fixture, expected_sha256=digest, expected_count=900
        )
    with pytest.raises(ValueError, match="missing or SHA-256"):
        validate_frozen_separation(
            [train], [validation], tmp_path / "missing", expected_sha256=digest, expected_count=1
        )


def test_frozen_overlap_in_validation_is_rejected(tmp_path):
    from training.multilingual_nli.data import validate_frozen_separation

    fixture = tmp_path / "frozen.jsonl"
    fixture.write_text(
        json.dumps(
            {
                "id": "frozen-id",
                "source_group_id": "frozen-family",
                "exact_evidence_passage": "Evidence",
                "original_claim": "Claim",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    train = record("train", "en", "train", "train-family")
    validation = {
        **record("val", "hi", "validation", "val-family"),
        "premise": "evidence",
        "hypothesis": "claim",
    }
    with pytest.raises(ValueError, match="text overlaps"):
        validate_frozen_separation(
            [train], [validation], fixture, expected_sha256=sha256(fixture), expected_count=1
        )


def test_unresolved_provenance_blocks_training_unconditionally():
    from training.multilingual_nli.data import require_verified_provenance

    with pytest.raises(ValueError, match="Training blocked"):
        require_verified_provenance()
