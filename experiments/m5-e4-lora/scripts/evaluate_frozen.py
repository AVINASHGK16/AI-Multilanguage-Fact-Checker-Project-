"""One held-out M5-E2 comparison, only after pilot is frozen; never use for tuning."""

from __future__ import annotations
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import platform
from time import perf_counter

from download_model import sha as file_sha, verify as verify_base
from prepare_data import FROZEN_SHA256, parse_pair

LABELS = ["entailment", "neutral", "contradiction"]


def read_rows(path: Path) -> list[dict]:
    if file_sha(path) != FROZEN_SHA256:
        raise ValueError("Frozen benchmark SHA-256 mismatch: evaluation cancelled")
    rows = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError(f"Nonobject benchmark row {i}")
        premise, hyp, label = parse_pair(row)
        if label is None:
            raise ValueError("Benchmark row lacks gold label")
        language = row.get("claim_language", row.get("language", row.get("lang")))
        if language not in ("en", "hi", "kn"):
            # No inferred language for an evaluation: direction must be explicit.
            raise ValueError(
                f"Missing/unsupported claim language at benchmark row {i}: {language!r}"
            )
        rows.append(
            dict(
                id=row.get("id", f"row-{i}"),
                premise=premise,
                hypothesis=hyp,
                label=label,
                language=language,
            )
        )
    if len(rows) != 900:
        raise ValueError(f"Expected exactly 900 benchmark records, observed {len(rows)}")
    return rows


def summarize(rows: list[dict]) -> dict:
    from sklearn.metrics import (
        accuracy_score,
        f1_score,
        precision_recall_fscore_support,
        confusion_matrix,
    )

    if not rows:
        raise ValueError("No predictions")
    gold = [r["gold_label"] for r in rows]
    pred = [r["prediction"] for r in rows]
    precision, recall, f1, support = precision_recall_fscore_support(
        gold, pred, labels=[0, 1, 2], zero_division=0
    )
    return {
        "n": len(rows),
        "accuracy": float(accuracy_score(gold, pred)),
        "macro_f1": float(f1_score(gold, pred, labels=[0, 1, 2], average="macro", zero_division=0)),
        "neutral_recall": float(recall[1]),
        "confusion_matrix_rows_gold_columns_prediction": confusion_matrix(
            gold, pred, labels=[0, 1, 2]
        ).tolist(),
        "labels_order": LABELS,
        "per_class": {
            LABELS[i]: dict(
                precision=float(precision[i]),
                recall=float(recall[i]),
                f1=float(f1[i]),
                support=int(support[i]),
            )
            for i in range(3)
        },
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--frozen", type=Path, required=True)
    p.add_argument("--base", type=Path, default=Path("model/base"))
    p.add_argument(
        "--adapter", type=Path, help="LoRA adapter output folder; omit for pretrained baseline"
    )
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--batch-size", type=int, default=2)
    p.add_argument("--max-length", type=int, default=128)
    a = p.parse_args()
    if a.batch_size < 1 or not 1 <= a.max_length <= 512:
        p.error("Invalid batch size or max length")
    verify_base(a.base)
    inputs = read_rows(a.frozen)
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from peft import PeftModel

    model = AutoModelForSequenceClassification.from_pretrained(
        a.base, local_files_only=True, use_safetensors=True, trust_remote_code=False
    )
    if dict(model.config.id2label) != {0: "entailment", 1: "neutral", 2: "contradiction"}:
        raise ValueError("Baseline checkpoint label mapping mismatch")
    if a.adapter:
        if not (a.adapter / "adapter_config.json").exists():
            raise ValueError("Missing LoRA adapter_config.json; evaluation cannot continue")
        model = PeftModel.from_pretrained(
            model, a.adapter, is_trainable=False, local_files_only=True
        )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()
    tokenizer = AutoTokenizer.from_pretrained(
        a.base, local_files_only=True, trust_remote_code=False, use_fast=True
    )
    outputs = []
    tic = perf_counter()
    for start in range(0, len(inputs), a.batch_size):
        chunk = inputs[start : start + a.batch_size]
        tokens = tokenizer(
            [x["premise"] for x in chunk],
            [x["hypothesis"] for x in chunk],
            padding=True,
            truncation=True,
            max_length=a.max_length,
            return_tensors="pt",
        )
        tokens = {k: v.to(device) for k, v in tokens.items()}
        with torch.inference_mode():
            probs = model(**tokens).logits.float().softmax(dim=-1).cpu().tolist()
        for entry, scores in zip(chunk, probs, strict=True):
            if len(scores) != 3:
                raise RuntimeError("Unexpected model output dimensions")
            if not all(
                math.isfinite(score) and 0 <= score <= 1 for score in scores
            ) or not math.isclose(sum(scores), 1, abs_tol=1e-5):
                raise ValueError(f"Invalid probabilities for frozen example {entry['id']}")
            outputs.append(
                {
                    "id": entry["id"],
                    "language": entry["language"],
                    "gold_label": entry["label"],
                    "prediction": int(max(range(3), key=lambda i: scores[i])),
                    "scores": {LABELS[i]: float(scores[i]) for i in range(3)},
                    "model_type": "lora_adapter" if a.adapter else "pretrained_baseline",
                }
            )
    elapsed = perf_counter() - tic
    a.output.mkdir(parents=True, exist_ok=True)
    with (a.output / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for row in outputs:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    grouped = defaultdict(list)
    for row in outputs:
        grouped[row["language"]].append(row)
    report = {
        "utc": datetime.now(timezone.utc).isoformat(),
        "model_type": "lora_adapter" if a.adapter else "pretrained_baseline",
        "frozen_test_sha256": FROZEN_SHA256,
        "model_revision": "8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c",
        "max_length": a.max_length,
        "batch_size": a.batch_size,
        "hardware": device,
        "python": platform.python_version(),
        "torch": torch.__version__,
        "total_inference_seconds": elapsed,
        "by_claim_language": {lang: summarize(rows) for lang, rows in sorted(grouped.items())},
        "descriptive_aggregate_not_900_independent_samples": summarize(outputs),
        "limitations": [
            "Translated data and unknown original family alignment; not 900 independent observations.",
            "Baseline may have seen related MNLI/XNLI examples upstream.",
            "NLI relation is not a real-world factual truth verdict.",
            "Do not select training hyperparameters based on these test results.",
        ],
    }
    (a.output / "metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
