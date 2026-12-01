"""Local CUDA LoRA fine-tuning pilot; never trains on frozen test data."""

from __future__ import annotations

import argparse
import json
import platform
from datetime import UTC, datetime
from pathlib import Path

from data import (
    LABELS,
    read_records,
    require_verified_provenance,
    sha256,
    validate_disjoint,
    validate_frozen_separation,
    verify_model_snapshot,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path)
    parser.add_argument("--validation", required=True, type=Path)
    parser.add_argument("--frozen-test", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument(
        "--model-checksums",
        type=Path,
        default=Path("training/multilingual_nli/model_checksums.json"),
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--acknowledge-translated-pilot-risk", action="store_true")
    args = parser.parse_args()
    train = read_records(args.train, "train")
    validation = read_records(args.validation, "validation")
    validate_disjoint(train, validation)
    validate_frozen_separation(train, validation, args.frozen_test)
    require_verified_provenance()
    # Translated benchmark source families are not independently established.
    if (
        any(row["dataset_type"] == "translated_pilot" for row in train + validation)
        and not args.acknowledge_translated_pilot_risk
    ):
        raise SystemExit("Translated pilot data requires explicit risk acknowledgment")
    if not args.model.is_dir() or not (args.model / "config.json").is_file():
        raise SystemExit(
            "A verified local model checkpoint is required; runtime downloads are disabled"
        )
    verify_model_snapshot(args.model, args.model_checksums)
    if args.output.resolve() == args.model.resolve() or args.output.resolve().is_relative_to(
        args.model.resolve()
    ):
        raise SystemExit("Refusing to overwrite the pretrained base model")

    import torch
    from peft import LoraConfig, TaskType, get_peft_model
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        Trainer,
        TrainingArguments,
    )

    if not torch.cuda.is_available():
        raise SystemExit("CUDA not available. Do not run model fine-tuning on CPU by accident.")
    tokenizer = AutoTokenizer.from_pretrained(
        args.model, local_files_only=True, trust_remote_code=False
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        args.model,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        torch_dtype=torch.float16,
    )
    if [model.config.id2label.get(i) for i in range(3)] != list(LABELS):
        raise SystemExit(
            "Unrecognized base checkpoint label order; expected entailment/neutral/contradiction"
        )
    linear_names = {
        name.rsplit(".", 1)[-1]
        for name, module in model.named_modules()
        if isinstance(module, torch.nn.Linear)
    }
    if not {"query_proj", "value_proj", "classifier"} <= linear_names:
        raise SystemExit("Inspect model layer names before configuring LoRA targets")
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.SEQ_CLS,
            r=8,
            lora_alpha=16,
            lora_dropout=0.05,
            target_modules=["query_proj", "value_proj"],
            modules_to_save=["classifier"],
        ),
    )
    if args.smoke:
        train = train[:16]
        validation = validation[:8]
    max_length = 128

    class NLIDataset(torch.utils.data.Dataset):
        def __init__(self, rows: list[dict[str, str]]):
            self.items = []
            for row in rows:
                entry = tokenizer(
                    row["premise"],
                    row["hypothesis"],
                    truncation=True,
                    max_length=max_length,
                )
                entry["labels"] = LABELS.index(row["label"])
                self.items.append(entry)

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, index: int) -> dict:
            return self.items[index]

    args.output.mkdir(parents=True, exist_ok=True)
    params = TrainingArguments(
        output_dir=str(args.output / "training_state"),
        num_train_epochs=1,
        max_steps=2 if args.smoke else -1,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=2,
        gradient_accumulation_steps=4 if args.smoke else 8,
        learning_rate=1e-4,
        fp16=True,
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=1 if args.smoke else 10,
        report_to="none",
        seed=42,
    )
    trainer = Trainer(
        model=model,
        args=params,
        train_dataset=NLIDataset(train),
        eval_dataset=NLIDataset(validation),
        data_collator=DataCollatorWithPadding(tokenizer),
    )
    outcome = trainer.train()
    model.save_pretrained(args.output / "adapter")
    (args.output / "training_manifest.json").write_text(
        json.dumps(
            {
                "created_at_utc": datetime.now(UTC).isoformat(),
                "status": "smoke_only" if args.smoke else "experimental_pilot",
                "model_source": str(args.model),
                "train_sha256": sha256(args.train),
                "validation_sha256": sha256(args.validation),
                "train_count": len(train),
                "validation_count": len(validation),
                "model_label_order": list(LABELS),
                "max_pair_length": max_length,
                "training_loss": float(outcome.training_loss),
                "hardware": torch.cuda.get_device_name(0),
                "torch_version": torch.__version__,
                "python_version": platform.python_version(),
                "limitations": [
                    "Translated datasets are not independently reviewed PIB evidence.",
                    "LoRA classification accuracy is not fact-checking accuracy.",
                    "Do not use the frozen test set for model selection.",
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
