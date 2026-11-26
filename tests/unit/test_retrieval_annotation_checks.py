import csv
from pathlib import Path

from scripts.check_retrieval_annotations import check


def test_blank_template_is_not_a_reviewed_dataset() -> None:
    assert check(Path("docs/research/rag6-annotation-template.csv"))


def test_family_leakage_and_unreviewed_records_are_rejected(tmp_path: Path) -> None:
    template = Path("docs/research/rag6-annotation-template.csv")
    fields = template.read_text(encoding="utf-8").strip().split(",")
    path = tmp_path / "reviews.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for split in ("dev", "test"):
            writer.writerow(
                {
                    "claim_id": "c1",
                    "claim_text": "claim",
                    "claim_language": "en",
                    "source_family_id": "family",
                    "split": split,
                }
            )
    errors = check(path)
    assert any("crosses splits" in error for error in errors)
    assert any("not accepted" in error for error in errors)
