"""Prepare an unreviewed local worksheet from admitted, intact PIB excerpts."""

import argparse
import csv
import json
from pathlib import Path

from aiml24.retrieval.passage_index import Document, PassageIndex
from aiml24.retrieval.real_source import _admitted, _validated_candidate

QUERIES = (
    ("rag7-en-01", "en", "NMMSS provides scholarships to eligible students."),
    ("rag7-hi-01", "hi", "पात्र विद्यार्थियों को छात्रवृत्ति मिलती है।"),
    ("rag7-kn-01", "kn", "ಅರ್ಹ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ವಿದ್ಯಾರ್ಥಿವೇತನ ದೊರೆಯುತ್ತದೆ."),
)
FIELDS = (
    "query_id",
    "query_language",
    "claim",
    "source_family",
    "document_id",
    "passage_id",
    "indexed_passage_id",
    "source_url",
    "publisher",
    "publication_date",
    "capture_sha256",
    "exact_passage",
    "relevance",
    "relation",
    "date_mismatch",
    "amount_mismatch",
    "entity_mismatch",
    "sufficient_evidence",
    "reviewer_id",
    "review_date_utc",
    "reviewer_rationale",
    "disagreement_status",
    "adjudicator_id",
    "adjudication",
    "review_status",
)


def prepare(manifest: Path, root: Path, output: Path) -> int:
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    rows = []
    for record in payload["passages"]:
        if not _admitted(record) or _validated_candidate(record, root) is None:
            continue
        document = Document(
            record["passage_id"],
            record["excerpt"],
            record["url"],
            record["publisher"],
            record["passage_id"],
            record["language"],
            record["published_at"],
            "admitted_verified",
            record["content_sha256"],
        )
        indexed = PassageIndex.build("review", (document,)).passages
        if len(indexed) != 1 or indexed[0].text != record["excerpt"]:
            raise ValueError("Review packet requires one exact indexed passage per source excerpt")
        for query_id, language, claim in QUERIES:
            rows.append(
                {
                    "query_id": query_id,
                    "query_language": language,
                    "claim": claim,
                    "source_family": "pib-nmmss",
                    "document_id": record["document_id"],
                    "passage_id": record["passage_id"],
                    "indexed_passage_id": indexed[0].passage_id,
                    "source_url": record["url"],
                    "publisher": record["publisher"],
                    "publication_date": record["published_at"],
                    "capture_sha256": record["content_sha256"],
                    "exact_passage": record["excerpt"],
                }
            )
    if output.exists():
        raise FileExistsError("Refusing to overwrite an existing review sheet")
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--capture-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(f"Wrote {prepare(args.manifest, args.capture_root, args.output)} unreviewed rows.")
