"""Evaluate baseline or LoRA NLI on explicit labeled English/Hindi/Kannada records."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from typing import Any

from data import LABELS, classification_metrics, read_records, sha256, verify_model_snapshot


def evaluate(
    records: list[dict[str, str]], tokenizer: Any, model: Any, device: str, max_length: int
) -> list[dict[str, str]]:
    import torch

    outputs: list[dict[str, str]] = []
    for row in records:
        tokens = tokenizer(
            row["premise"],
            row["hypothesis"],
            truncation=True,
            max_length=max_length,
            return_tensors="pt",
        )
        tokens = {key: value.to(device) for key, value in tokens.items()}
        with torch.inference_mode():
            scores = model(**tokens).logits.float().softmax(dim=-1)[0].cpu().tolist()
        if len(scores) != 3:
            raise RuntimeError("Expected exactly three NLI classes")
        predicted = LABELS[max(range(3), key=lambda i: scores[i])]
        outputs.append({**row, "prediction": predicted})
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", required=True, type=Path)
    parser.add_argument("--split", choices=("validation", "test"), required=True)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument(
        "--model-checksums",
        type=Path,
        default=Path("training/multilingual_nli/model_checksums.json"),
    )
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--expected-labels-sha256", required=True)
    parser.add_argument("--max-length", type=int, default=128)
    args = parser.parse_args()
    if not 1 <= args.max_length <= 512:
        parser.error("--max-length must be between 1 and 512")
    expected = args.expected_labels_sha256.lower()
    if len(expected) != 64 or any(char not in "0123456789abcdef" for char in expected):
        parser.error("Expected SHA-256 must be 64 hexadecimal characters")
    if sha256(args.labels) != expected:
        raise SystemExit("Evaluation labels hash mismatch; refusing to use changed data")
    records = read_records(args.labels, args.split)
    if not args.model.is_dir():
        raise SystemExit("Local verified base model directory is unavailable")
    verify_model_snapshot(args.model, args.model_checksums)
    if args.adapter and not (args.adapter / "adapter_config.json").exists():
        raise SystemExit("Configured local LoRA adapter is unavailable")

    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False, use_safetensors=True
    )
    if [model.config.id2label.get(i) for i in range(3)] != list(LABELS):
        raise SystemExit("Unexpected checkpoint label order")
    if args.adapter:
        from peft import PeftModel

        model = PeftModel.from_pretrained(
            model, args.adapter, is_trainable=False, local_files_only=True
        )
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    model.eval()
    started = perf_counter()
    outputs = evaluate(records, tokenizer, model, device, args.max_length)
    groups: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in outputs:
        groups[row["language"]].append(row)
    report = {
        "created_at_utc": datetime.now(UTC).isoformat(),
        "dataset_sha256": expected,
        "split": args.split,
        "model_type": "lora" if args.adapter else "pretrained",
        "hardware": device,
        "max_pair_tokens": args.max_length,
        "duration_seconds": perf_counter() - started,
        "overall_diagnostic": classification_metrics(outputs),
        "by_language": {
            language: classification_metrics(rows) for language, rows in sorted(groups.items())
        },
        "limitations": [
            "NLI labels are not fact-checking truth verdicts.",
            "Translated or synthetic data are not independent real-world evaluation.",
            "A frozen test split must never be used for hyperparameter tuning.",
        ],
    }
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "metrics.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (args.output / "predictions.jsonl").open("w", encoding="utf-8") as handle:
        for row in outputs:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
