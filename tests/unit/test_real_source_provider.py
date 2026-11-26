import json
from pathlib import Path

from aiml24.retrieval.real_source import M3E2RealSourceProvider


def test_pending_or_missing_corpus_is_not_ready(tmp_path: Path) -> None:
    provider = M3E2RealSourceProvider(tmp_path / "missing.json")
    batch = provider.retrieve_candidates("student assistance")
    assert batch.corpus_ready is False
    assert batch.candidates == ()


def test_test_only_admitted_fixture_is_searchable() -> None:
    fixture = Path(__file__).parents[1] / "fixtures" / "m3_e2_test_only_admitted.json"
    batch = M3E2RealSourceProvider(fixture).retrieve_candidates("eligible student assistance")
    assert batch.corpus_ready is True
    assert batch.candidates[0].passage_id == "test-pib-001"
    assert batch.candidates[0].excerpt == batch.candidates[0].source.recorded_excerpt


def test_withdrawn_or_superseded_record_is_not_admitted(tmp_path: Path) -> None:
    fixture_dir = Path(__file__).parents[1] / "fixtures"
    payload = json.loads(
        (fixture_dir / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8")
    )
    record = payload["passages"][0]
    (tmp_path / record["snapshot_ref"]).write_bytes(
        (fixture_dir / record["snapshot_ref"]).read_bytes()
    )
    manifest = tmp_path / "corpus.json"
    for field, invalid in (("withdrawal_status", "withdrawn"), ("superseded", True)):
        original = record[field]
        record[field] = invalid
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        assert not M3E2RealSourceProvider(manifest).retrieve_candidates("student").corpus_ready
        record[field] = original


def test_pending_and_tampered_capture_are_excluded(tmp_path: Path) -> None:
    fixture_dir = Path(__file__).parents[1] / "fixtures"
    payload = json.loads(
        (fixture_dir / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8")
    )
    record = payload["passages"][0]
    manifest = tmp_path / "corpus.json"
    capture = tmp_path / record["snapshot_ref"]
    capture.write_bytes((fixture_dir / record["snapshot_ref"]).read_bytes())
    record["admission_status"] = "pending_human_review"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    assert not M3E2RealSourceProvider(manifest).retrieve_candidates("student").corpus_ready
    record["admission_status"] = "admitted"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    capture.write_text("tampered", encoding="utf-8")
    assert not M3E2RealSourceProvider(manifest).retrieve_candidates("student").corpus_ready


def test_incomplete_review_is_excluded(tmp_path: Path) -> None:
    fixture_dir = Path(__file__).parents[1] / "fixtures"
    payload = json.loads(
        (fixture_dir / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8")
    )
    record = payload["passages"][0]
    (tmp_path / record["snapshot_ref"]).write_bytes(
        (fixture_dir / record["snapshot_ref"]).read_bytes()
    )
    manifest = tmp_path / "corpus.json"
    for field, invalid in (
        ("reuse_review_status", "pending_human_review"),
        ("reuse_review_status", None),
        ("reviewed_at", "not-a-timestamp"),
        ("reviewed_at", "2026-01-01T00:00:00"),
    ):
        original = record[field]
        record[field] = invalid
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        assert not M3E2RealSourceProvider(manifest).retrieve_candidates("student").corpus_ready
        record[field] = original


def test_superseded_deadline_notice_is_attached_to_passage(tmp_path: Path) -> None:
    fixture_dir = Path(__file__).parents[1] / "fixtures"
    payload = json.loads(
        (fixture_dir / "m3_e2_test_only_admitted.json").read_text(encoding="utf-8")
    )
    record = payload["passages"][0]
    record["temporal_relevance_status"] = "historical_deadline_passed"
    (tmp_path / record["snapshot_ref"]).write_bytes(
        (fixture_dir / record["snapshot_ref"]).read_bytes()
    )
    manifest = tmp_path / "corpus.json"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    candidate = M3E2RealSourceProvider(manifest).retrieve_candidates("student").candidates[0]
    assert candidate.source.potentially_outdated
    assert candidate.source.temporal_notice is not None
    assert "superseded" in candidate.source.temporal_notice
