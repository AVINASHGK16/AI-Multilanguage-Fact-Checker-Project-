"""Apply an explicit maintainer review to the separate PIB-9 corpus manifest."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from aiml24.retrieval.real_source import _admitted, _validated_candidate

REVIEWABLE = {"pib-2071319-hi-p1", "pib-2275232-kn-p1", "pib-1861345-kn-p1"}
CHECKS = (
    "url_publisher_excerpt_hash",
    "reuse_and_third_party",
    "ist_basis",
    "withdrawal_and_corrections",
    "supersession_and_applicability",
)


def apply_review(manifest: Path, capture_root: Path, review: dict[str, Any]) -> None:
    """Record only explicit decisions; do not silently fill missing human checks."""
    payload = json.loads(manifest.read_text(encoding="utf-8"))
    identity = review.get("passage_id")
    if identity not in REVIEWABLE:
        raise ValueError("Not a PIB-9 reviewable passage")
    matches = [row for row in payload["passages"] if row.get("passage_id") == identity]
    if len(matches) != 1:
        raise ValueError("Missing or duplicate source record")
    row = matches[0]
    if row.get("admission_status") != "pending_human_review":
        raise ValueError("Source already has a decision; refusing to overwrite it")
    name, stamp, notes = review.get("reviewer"), review.get("reviewed_at"), review.get("notes")
    if (
        not isinstance(name, str)
        or not name.strip()
        or not isinstance(notes, str)
        or not notes.strip()
    ):
        raise ValueError("Reviewer and review notes are required")
    if not isinstance(stamp, str):
        raise ValueError("Actual timezone-aware review timestamp required")
    reviewed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if reviewed.utcoffset() is None or reviewed.astimezone(UTC) > datetime.now(UTC):
        raise ValueError("Review time must be timezone-aware and not in the future")
    precision = review.get("reviewed_at_precision")
    if precision not in {"exact", "approximate"}:
        raise ValueError("Explicit timestamp precision is required")
    decision = review.get("decision")
    if decision not in {"approve", "reject"}:
        raise ValueError("Decision must be approve or reject")
    if any(
        review.get(key) != row.get(key)
        for key in ("url", "publisher", "excerpt", "content_sha256", "published_displayed_at")
    ):
        raise ValueError("Reviewed source details differ from the manifest")
    if _validated_candidate(row, capture_root) is None:
        raise ValueError("Retained capture or exact excerpt failed verification")
    updated = dict(
        row,
        reviewed_by=name.strip(),
        reviewed_at=reviewed.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        reviewed_at_precision=precision,
        review_independence="repository_maintainer",
        review_notes=notes.strip(),
    )
    if decision == "reject":
        updated.update(admission_status="rejected", review_decision="rejected")
    else:
        applicability = review.get("temporal_applicability")
        if applicability not in {"current", "historical_only", "unknown"}:
            raise ValueError(
                "Explicit current, historical-only or unknown applicability is required"
            )
        displayed = datetime.strptime(str(row["published_displayed_at"]), "%d %b %Y %I:%M%p")
        published = datetime.fromisoformat(str(row["published_at"]).replace("Z", "+00:00"))
        from datetime import timedelta, timezone

        expected = displayed.replace(tzinfo=timezone(timedelta(hours=5, minutes=30))).astimezone(
            UTC
        )
        if published != expected:
            raise ValueError("Published time does not match the reviewed IST conversion")
        completed = (
            all(review.get(key) is True for key in CHECKS)
            and review.get("withdrawal_status") == "active_at_review"
            and review.get("superseded") is False
            and applicability in {"current", "historical_only"}
        )
        updated.update(
            admission_status="admitted" if completed else "pending_human_review",
            review_decision="approved" if completed else "approval_pending_checks",
            provenance_verified=review.get("url_publisher_excerpt_hash") is True,
            reuse_review_status=(
                "approved_for_attributed_historical_retrieval"
                if applicability == "historical_only"
                else "approved_for_attributed_retrieval"
            )
            if review.get("reuse_and_third_party") is True
            else "pending_human_review",
            published_time_status="human_confirmed"
            if review.get("ist_basis") is True
            else row["published_time_status"],
            withdrawal_status="active_at_review"
            if review.get("withdrawal_status") == "active_at_review"
            and review.get("withdrawal_and_corrections") is True
            else "unknown_at_review",
            superseded=review.get("superseded"),
            temporal_relevance_status=applicability,
            supersession_review_status="reviewed_by_maintainer"
            if review.get("superseded") is not None
            else "outcome_unknown",
            review_checks={key: review.get(key) is True for key in CHECKS},
        )
        if completed and not _admitted(updated):
            raise ValueError("The source does not meet the existing admission contract")
    payload["passages"][payload["passages"].index(row)] = updated
    temporary = manifest.with_suffix(manifest.suffix + ".tmp")
    if temporary.exists():
        raise FileExistsError("Temporary file already exists")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(manifest)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--capture-root", required=True, type=Path)
    parser.add_argument("--review", required=True, type=Path)
    args = parser.parse_args()
    if args.manifest.name != "pib9-reviewed-corpus-v1.json":
        raise ValueError("Only the separate PIB-9 corpus can be edited by this tool")
    apply_review(
        args.manifest, args.capture_root, json.loads(args.review.read_text(encoding="utf-8"))
    )
    print("Review recorded in the PIB-9 manifest.")


if __name__ == "__main__":
    main()
