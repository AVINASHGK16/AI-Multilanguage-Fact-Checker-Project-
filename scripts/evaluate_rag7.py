"""Evaluate only externally reviewed, frozen retrieval judgments; no truth verdicts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from aiml24.retrieval.hybrid import HybridRetriever
from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.semantic import LocalE5Encoder, SemanticIndex


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_time(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).utcoffset() == timedelta(0)
    except ValueError:
        return False


def load_frozen(
    labels: Path, corpus: Path, manifest: Path
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Check frozen inputs; independent verification of attestations remains human work."""
    lock = json.loads(manifest.read_text(encoding="utf-8"))
    data = json.loads(labels.read_text(encoding="utf-8"))
    source = json.loads(corpus.read_text(encoding="utf-8"))
    if lock.get("labels_sha256") != sha(labels) or lock.get("corpus_sha256") != sha(corpus):
        raise ValueError("Frozen label or corpus hash mismatch")
    if (
        lock.get("human_review_confirmed") is not True
        or not lock.get("confirmed_by")
        or not utc_time(lock.get("frozen_at_utc"))
    ):
        raise ValueError("Independent human review has not been confirmed")
    frozen_at = datetime.fromisoformat(lock["frozen_at_utc"].replace("Z", "+00:00"))
    queries = data.get("queries", [])
    if not queries:
        raise ValueError("No reviewed queries")
    doc_families = source.get("document_families", {})
    family_splits = source.get("family_splits", {})
    doc_ids = {doc["document_id"] for doc in source.get("documents", [])}
    if (
        not doc_ids
        or set(doc_families) != doc_ids
        or any(family_splits.get(family) not in {"dev", "test"} for family in doc_families.values())
    ):
        raise ValueError("Every source document requires a family and split")
    seen_sources: dict[tuple[str, str], str] = {}
    for doc in source["documents"]:
        split = family_splits[doc_families[doc["document_id"]]]
        for kind, value in (("source", doc["source_identifier"]), ("exact text", doc["text"])):
            key = (kind, value)
            if key in seen_sources and seen_sources[key] != split:
                raise ValueError(f"Duplicate {kind} crosses development and test")
            seen_sources[key] = split
    families: dict[str, set[str]] = defaultdict(set)
    ids: set[str] = set()
    for row in queries:
        if row.get("review_status") != "accepted":
            raise ValueError("Unreviewed query; do not evaluate")
        reviewers = row.get("reviewers", [])
        if (
            len(reviewers) != 2
            or not all(
                isinstance(x, dict)
                and isinstance(x.get("id"), str)
                and x["id"].strip()
                and isinstance(x.get("qualification"), str)
                and x["qualification"].strip()
                and utc_time(x.get("reviewed_at_utc"))
                for x in reviewers
            )
            or reviewers[0]["id"].casefold() == reviewers[1]["id"].casefold()
        ):
            raise ValueError("Two distinct reviewers are required")
        if any(
            datetime.fromisoformat(r["reviewed_at_utc"].replace("Z", "+00:00")) > frozen_at
            for r in reviewers
        ):
            raise ValueError("Review occurred after freeze")
        if not isinstance(row.get("disagreement"), bool):
            raise ValueError("Missing disagreement status")
        if row["disagreement"] and (
            not row.get("adjudicated_by")
            or row["adjudicated_by"].casefold() in {r["id"].casefold() for r in reviewers}
            or not utc_time(row.get("adjudicated_at_utc"))
        ):
            raise ValueError("Unresolved disagreement")
        if (
            row["disagreement"]
            and datetime.fromisoformat(row["adjudicated_at_utc"].replace("Z", "+00:00")) > frozen_at
        ):
            raise ValueError("Adjudication occurred after freeze")
        if row.get("language") not in {"kn", "hi", "en"} or row.get("split") not in {"dev", "test"}:
            raise ValueError("Invalid language or split")
        if not row.get("query_id") or row["query_id"] in ids or not row.get("claim", "").strip():
            raise ValueError("Missing or duplicate query ID or claim")
        ids.add(row["query_id"])
        family = row.get("source_family")
        if not isinstance(family, str) or not family:
            raise ValueError("Missing source family")
        if family_splits.get(family) != row["split"]:
            raise ValueError("Query family does not belong to its split")
        families[family].add(row["split"])
        judgments = row.get("judgments")
        if not isinstance(judgments, dict) or any(
            type(v) is not int or v not in {0, 1, 2} for v in judgments.values()
        ):
            raise ValueError("Judgments must map passage IDs to graded labels 0, 1 or 2")
        if not isinstance(row.get("no_relevant_evidence"), bool):
            raise ValueError("Missing no-evidence decision")
    if any(len(splits) > 1 for splits in families.values()):
        raise ValueError("Source family occurs across development and test")
    return data, source


def metrics(ranks: list[str], judgments: dict[str, int]) -> dict[str, float | bool | None]:
    relevant = {key for key, grade in judgments.items() if grade > 0}
    if not relevant:
        return {
            "recall3": None,
            "recall5": None,
            "mrr10": None,
            "ndcg10": None,
            "returned_any": bool(ranks),
        }
    found = [rank for rank, key in enumerate(ranks[:10], 1) if key in relevant]
    dcg = sum(
        (2 ** judgments.get(key, 0) - 1) / math.log2(rank + 1)
        for rank, key in enumerate(ranks[:10], 1)
    )
    ideal = sorted(judgments.values(), reverse=True)[:10]
    idcg = sum((2**grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(ideal, 1))
    return {
        "recall3": len(relevant.intersection(ranks[:3])) / len(relevant),
        "recall5": len(relevant.intersection(ranks[:5])) / len(relevant),
        "mrr10": 1 / min(found) if found else 0.0,
        "ndcg10": dcg / idcg,
        "returned_any": bool(ranks),
    }


def run(
    labels: Path, corpus: Path, manifest: Path, model: Path, split: str
) -> list[dict[str, Any]]:
    data, source = load_frozen(labels, corpus, manifest)
    docs = tuple(
        Document(**row)
        for row in source["documents"]
        if source["family_splits"][source["document_families"][row["document_id"]]] == split
    )
    index = PassageIndex.build(source["corpus_id"], docs)
    all_ids = {p.passage_id for p in index.passages}
    selected = [q for q in data["queries"] if q["split"] == split]
    if not selected:
        raise ValueError("No reviewed queries for selected split")
    for row in selected:
        if set(row["judgments"]) != all_ids:
            raise ValueError("Every passage requires a reviewed judgment for this query")
        if row["no_relevant_evidence"]:
            if set(row["judgments"]) != all_ids or any(row["judgments"].values()):
                raise ValueError("No-evidence claims require complete all-irrelevant corpus review")
        elif not any(row["judgments"].values()):
            raise ValueError("Missing relevant judgment or no-evidence decision")
    engine = HybridRetriever(index, SemanticIndex(index, LocalE5Encoder(model)))
    output = []
    for row in selected:
        for method in ("bm25", "semantic", "hybrid"):
            result = engine.search(row["claim"], method, top_k=10)
            if result.status != "completed":
                raise RuntimeError(result.error or "retrieval unavailable")
            ranks = [h.passage.passage_id for h in result.hits]
            output.append(
                {
                    "query_id": row["query_id"],
                    "language": row["language"],
                    "method": method,
                    "ranked_ids": ranks,
                    "latency_ms": result.latency_ns / 1e6,
                    **metrics(ranks, row["judgments"]),
                }
            )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("labels", "corpus", "manifest", "model"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--split", choices=("dev", "test"), required=True)
    args = parser.parse_args()
    rows = run(args.labels, args.corpus, args.manifest, args.model, args.split)
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))
    for language in ("kn", "hi", "en"):
        for method in ("bm25", "semantic", "hybrid"):
            group = [r for r in rows if r["language"] == language and r["method"] == method]
            positive = [r for r in group if r["recall3"] is not None]
            negative = [r for r in group if r["recall3"] is None]
            summary: dict[str, Any] = {
                "language": language,
                "method": method,
                "count": len(group),
                "positive_count": len(positive),
                "no_relevant_count": len(negative),
                "no_relevant_returned": sum(bool(r["returned_any"]) for r in negative),
            }
            for key in ("recall3", "recall5", "mrr10", "ndcg10"):
                summary[key] = sum(r[key] for r in positive) / len(positive) if positive else None
            summary["mean_latency_ms"] = (
                sum(r["latency_ms"] for r in group) / len(group) if group else None
            )
            print(json.dumps(summary))


if __name__ == "__main__":
    main()
