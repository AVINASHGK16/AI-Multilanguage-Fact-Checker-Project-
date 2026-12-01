"""Check review-sheet structure; does not certify human review or source rights."""

import csv
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path


def valid_time(value: str) -> bool:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.utcoffset() == timedelta(0)
    except ValueError:
        return False


def check(path: Path) -> list[str]:
    errors: list[str] = []
    families: dict[str, set[str]] = defaultdict(set)
    claims: dict[str, list[dict[str, str]]] = defaultdict(list)
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = set(reader.fieldnames or ())
        rows = list(reader)
    template = Path(__file__).resolve().parents[1] / "docs/research/rag6-annotation-template.csv"
    required = set(template.read_text(encoding="utf-8").strip().split(","))
    if not required.issubset(columns):
        return ["Missing required columns"]
    if not rows:
        return ["No reviewed rows; no evaluation set can be frozen"]
    for number, row in enumerate(rows, 2):

        def fail(message: str) -> None:
            errors.append(f"row {number}: {message}")

        if any(
            not row.get(k, "").strip()
            for k in ("claim_id", "claim_text", "claim_language", "source_family_id", "split")
        ):
            fail("missing claim, language, family or split")
        if row["split"] not in {"train", "dev", "test"}:
            fail("invalid split")
        families[row["source_family_id"]].add(row["split"])
        claims[row["claim_id"]].append(row)
        if row["review_status"] != "accepted":
            fail("not accepted; exclude from frozen evaluation")
        if row["relevance"] not in {"relevant", "irrelevant", "no_relevant_evidence"}:
            fail("invalid relevance")
        if row["relation"] not in {"supports", "contradicts", "unrelated", "none"}:
            fail("invalid relation")
        if row["relevance"] == "relevant" and row["relation"] not in {"supports", "contradicts"}:
            fail("relevant row requires supporting or contradicting relation")
        if row["relevance"] == "irrelevant" and row["relation"] != "unrelated":
            fail("irrelevant row requires unrelated relation")
        if row["relevance"] == "no_relevant_evidence" and row["relation"] != "none":
            fail("no-evidence row requires no relation")
        if row["relevance"] != "no_relevant_evidence" and any(
            not row[k].strip() for k in ("document_id", "passage_id", "passage_text")
        ):
            fail("passage judgment requires document, passage and text")
        if row["relevance"] == "no_relevant_evidence" and row["no_relevant_evidence"] != "yes":
            fail("no-evidence flag inconsistent")
        for reviewer in ("reviewer_1", "reviewer_2"):
            if any(
                not row.get(f"{reviewer}_{field}", "").strip()
                for field in ("id", "qualification", "decision", "rationale")
            ) or not valid_time(row.get(f"{reviewer}_utc", "")):
                fail(f"incomplete {reviewer} review")
        if row["reviewer_1_id"].casefold() == row["reviewer_2_id"].casefold():
            fail("reviewers must be distinct")
        decisions = {row["reviewer_1_decision"], row["reviewer_2_decision"]}
        if not decisions <= {"relevant", "irrelevant", "no_relevant_evidence"}:
            fail("invalid reviewer decision")
        if row["reviewer_1_decision"] != row["reviewer_2_decision"]:
            if any(
                not row.get(f"adjudicator_{field}", "").strip()
                for field in ("id", "decision", "rationale")
            ) or not valid_time(row.get("adjudicator_utc", "")):
                fail("disagreement requires adjudication")
            if row["adjudicator_decision"] != row["relevance"]:
                fail("final relevance must match adjudication")
            if row["adjudicator_id"].casefold() in {
                row["reviewer_1_id"].casefold(),
                row["reviewer_2_id"].casefold(),
            }:
                fail("adjudicator must be distinct")
        elif row["reviewer_1_decision"] != row["relevance"]:
            fail("final relevance must match reviewers")
    for family, splits in families.items():
        if len(splits) > 1:
            errors.append(f"family {family!r} crosses splits: {sorted(splits)}")
    for claim, group in claims.items():
        if any(r["no_relevant_evidence"] == "yes" for r in group) and any(
            r["relevance"] == "relevant" for r in group
        ):
            errors.append(f"claim {claim!r} has contradictory no-evidence labels")
    return errors


if __name__ == "__main__":
    failures = check(Path(sys.argv[1]))
    print("\n".join(failures) if failures else "No structural errors (human review not verified).")
    raise SystemExit(bool(failures))
