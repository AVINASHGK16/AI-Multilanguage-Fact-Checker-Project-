"""Offline validation of data guards; these are TOY tests, not NLI model evaluation."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_data import (
    parse_pair,
    label_int,
    canonical,
    prepare,
    pair_hash,
    positions_with_premises,
    read_source,
)
from train_lora import load_prepared


class DataGuards(unittest.TestCase):
    def test_label_mapping(self):
        self.assertEqual(
            [label_int(x) for x in ("entailment", "neutral", "contradiction")], [0, 1, 2]
        )
        with self.assertRaises(ValueError):
            label_int("unknown")

    def test_pair_order(self):
        self.assertEqual(
            parse_pair({"premise": "evidence", "hypothesis": "claim", "label": 2}),
            ("evidence", "claim", 2),
        )

    def test_unicode_normalization(self):
        self.assertEqual(canonical("A\u0301  B"), canonical("\u00c1 B"))
        self.assertEqual(pair_hash("p", "h"), pair_hash(" p ", "h"))

    def test_missing_approval_denied(self):
        with self.assertRaisesRegex(ValueError, "unresolved"):
            prepare(
                Path("unavailable"),
                Path("unavailable"),
                Path("unavailable"),
                {},
                allow_unresolved=False,
            )

    def test_source_rejects_wrong_envelope(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "rows.json"
            path.write_text(json.dumps({"validation": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "train"):
                read_source(path, split="train")

    def test_either_translation_excludes_position(self):
        raw = {
            lang: [{"premise": text, "hypothesis": "h", "label": 0} for text in premises]
            for lang, premises in {"kn": ["a", "b"], "hi": ["c", " d "]}.items()
        }
        self.assertEqual(positions_with_premises(raw, {"d"}), {1})

    def test_toy_group_splits(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            rows = []
            for i in range(30):
                rows.append(
                    {
                        "premise": f"premise {i // 3}",
                        "hypothesis": f"hypothesis {i}",
                        "label": i % 3,
                    }
                )
            for lang in ("kn", "hi"):
                for split in ("train", "dev"):
                    path = root / "raw" / f"forward/{split}/xnli_{lang}.json"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    split_key = "validation" if split == "dev" else "train"
                    path.write_text(
                        json.dumps({split_key: rows}, ensure_ascii=False), encoding="utf-8"
                    )
            cfg = {
                "train_examples_per_language": 9,
                "validation_examples_per_language": 3,
                "seed": 42,
                "dataset_revision": "toy",
            }
            result = prepare(
                root / "raw",
                root / "unused_benchmark",
                root / "prepared",
                cfg,
                allow_unresolved=True,
                small_fixture=True,
            )
            self.assertEqual(result["splits"]["train"]["rows"], 18)
            self.assertEqual(result["splits"]["validation"]["rows"], 6)
            train, val, manifest = load_prepared(root / "prepared")
            self.assertFalse(
                {r["source_family_proxy"] for r in train} & {r["source_family_proxy"] for r in val}
            )
            self.assertFalse({r["premise"] for r in train} & {r["premise"] for r in val})
            self.assertGreater(
                result["premise_grouping"][
                    "additional_source_positions_sharing_validation_premises"
                ],
                0,
            )
            self.assertTrue(manifest["pilot_only"])


if __name__ == "__main__":
    unittest.main()
