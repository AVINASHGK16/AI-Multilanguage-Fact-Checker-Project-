import json
from dataclasses import asdict
from pathlib import Path

import pytest

from aiml24.retrieval.passage_index import Document, PassageIndex
from scripts.evaluate_rag7 import load_frozen, metrics, run, sha


def test_metrics_and_no_evidence_denominators() -> None:
    result = metrics(["a", "b", "c"], {"a": 1, "b": 2, "c": 0})
    assert result["recall3"] == 1.0
    assert result["mrr10"] == 1.0
    assert 0 < result["ndcg10"] < 1  # type: ignore[operator]
    empty = metrics(["a"], {"a": 0})
    assert empty["recall3"] is None and empty["returned_any"] is True


def test_unreviewed_and_tampered_sets_cannot_run(tmp_path: Path) -> None:
    labels, corpus, manifest = (tmp_path / x for x in ("labels.json", "corpus.json", "lock.json"))
    labels.write_text(json.dumps({"queries": []}), encoding="utf-8")
    corpus.write_text(json.dumps({"documents": []}), encoding="utf-8")
    manifest.write_text(
        json.dumps(
            {
                "labels_sha256": sha(labels),
                "corpus_sha256": sha(corpus),
                "human_review_confirmed": False,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="review"):
        load_frozen(labels, corpus, manifest)
    labels.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="hash mismatch"):
        load_frozen(labels, corpus, manifest)


def test_test_only_review_fixture_runs_all_methods(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Encoder:
        def __init__(self, path: Path) -> None:
            pass

        def encode(self, text: str) -> tuple[float, ...]:
            return (1.0,) + (0.0,) * 383

    monkeypatch.setattr("scripts.evaluate_rag7.LocalE5Encoder", Encoder)
    doc = Document(
        "synthetic", "student support", "synthetic://test", "test", "test", "en", None, "synthetic"
    )
    index = PassageIndex.build("test", (doc,))
    labels, corpus, manifest = (tmp_path / x for x in ("labels.json", "corpus.json", "lock.json"))
    corpus.write_text(
        json.dumps(
            {
                "corpus_id": "test",
                "documents": [asdict(doc)],
                "document_families": {"synthetic": "test-family"},
                "family_splits": {"test-family": "test"},
            }
        ),
        encoding="utf-8",
    )
    reviewers = [
        {"id": name, "qualification": "test-only", "reviewed_at_utc": "2026-01-01T00:00:00Z"}
        for name in ("test-r1", "test-r2")
    ]
    labels.write_text(
        json.dumps(
            {
                "queries": [
                    {
                        "query_id": "test-only",
                        "claim": "student",
                        "language": "en",
                        "split": "test",
                        "source_family": "test-family",
                        "review_status": "accepted",
                        "reviewers": reviewers,
                        "disagreement": False,
                        "judgments": {index.passages[0].passage_id: 2},
                        "no_relevant_evidence": False,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    manifest.write_text(
        json.dumps(
            {
                "labels_sha256": sha(labels),
                "corpus_sha256": sha(corpus),
                "human_review_confirmed": True,
                "confirmed_by": "test-only",
                "frozen_at_utc": "2026-01-01T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    rows = run(labels, corpus, manifest, tmp_path, "test")
    assert {row["method"] for row in rows} == {"bm25", "semantic", "hybrid"}
    assert all(row["recall3"] == 1 for row in rows)

    changed = json.loads(labels.read_text(encoding="utf-8"))
    changed["queries"][0]["reviewers"][0]["reviewed_at_utc"] = "2026-01-02T00:00:00Z"
    labels.write_text(json.dumps(changed), encoding="utf-8")
    lock = json.loads(manifest.read_text(encoding="utf-8"))
    lock["labels_sha256"] = sha(labels)
    manifest.write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="after freeze"):
        load_frozen(labels, corpus, manifest)

    source = json.loads(corpus.read_text(encoding="utf-8"))
    other = dict(source["documents"][0], document_id="duplicate")
    source["documents"].append(other)
    source["document_families"]["duplicate"] = "dev-family"
    source["family_splits"]["dev-family"] = "dev"
    corpus.write_text(json.dumps(source), encoding="utf-8")
    lock["corpus_sha256"] = sha(corpus)
    manifest.write_text(json.dumps(lock), encoding="utf-8")
    with pytest.raises(ValueError, match="crosses development and test"):
        load_frozen(labels, corpus, manifest)
