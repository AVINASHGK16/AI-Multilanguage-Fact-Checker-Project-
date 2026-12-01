"""PIB-9 review admission remains fail-closed; reviewers below are test-only."""

import json
from pathlib import Path

import pytest

from aiml24.retrieval.real_source import _admitted
from scripts import pib9_review

MANIFEST = Path("tests/fixtures/pib9-reviewed-corpus-v1.json")
REVIEW = Path("docs/reviews/pib-2071319-hi-p1.json")


@pytest.fixture
def inputs(tmp_path, monkeypatch):
    manifest = tmp_path / "pib9-reviewed-corpus-v1.json"
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    row = next(r for r in payload["passages"] if r["passage_id"] == "pib-2071319-hi-p1")
    row["admission_status"] = "pending_human_review"
    manifest.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    review.update(reviewer="Test-only reviewer", reviewed_at="2025-01-01T10:00:00+05:30")
    monkeypatch.setattr(pib9_review, "_validated_candidate", lambda *_: object())
    return manifest, review


def row(manifest):
    return next(
        r
        for r in json.loads(manifest.read_text(encoding="utf-8"))["passages"]
        if r["passage_id"] == "pib-2071319-hi-p1"
    )


def test_unknown_withdrawal_remains_pending(inputs, tmp_path):
    manifest, review = inputs
    pib9_review.apply_review(manifest, tmp_path, review)
    assert row(manifest)["review_decision"] == "approval_pending_checks"
    assert not _admitted(row(manifest))
    assert row(manifest)["reviewed_at_precision"] == "approximate"


def test_test_only_complete_review_is_admitted(inputs, tmp_path):
    manifest, review = inputs
    review.update(withdrawal_status="active_at_review", superseded=False)
    pib9_review.apply_review(manifest, tmp_path, review)
    assert _admitted(row(manifest))
    assert row(manifest)["temporal_relevance_status"] == "historical_only"


def test_rejected_review_stays_excluded(inputs, tmp_path):
    manifest, review = inputs
    review["decision"] = "reject"
    pib9_review.apply_review(manifest, tmp_path, review)
    assert not _admitted(row(manifest))


def test_capture_failure_does_not_write(inputs, tmp_path, monkeypatch):
    manifest, review = inputs
    before = manifest.read_bytes()
    monkeypatch.setattr(pib9_review, "_validated_candidate", lambda *_: None)
    with pytest.raises(ValueError, match="capture"):
        pib9_review.apply_review(manifest, tmp_path, review)
    assert manifest.read_bytes() == before


def test_unqualified_time_rejected(inputs, tmp_path):
    manifest, review = inputs
    review["reviewed_at"] = "2025-01-01T10:00:00"
    with pytest.raises(ValueError, match="timezone"):
        pib9_review.apply_review(manifest, tmp_path, review)


def test_historical_only_is_held_for_review(inputs, tmp_path):
    from aiml24.evidence_evaluation.assessment import assess_evidence
    from aiml24.retrieval.real_source import _candidate

    manifest, review = inputs
    review.update(withdrawal_status="active_at_review", superseded=False)
    pib9_review.apply_review(manifest, tmp_path, review)
    candidate = _candidate(row(manifest), tmp_path)
    assert candidate.source.potentially_outdated
    assert assess_evidence("claim", candidate).readiness != "eligible_for_further_evaluation"
