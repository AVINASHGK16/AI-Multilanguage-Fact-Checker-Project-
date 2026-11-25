"""CUDA-only mDeBERTa NLI LoRA pilot. Reads the validated, isolated dataset manifest."""

from __future__ import annotations
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import platform
import random
from datetime import datetime, timezone
import numpy as np

from download_model import verify as verify_base, sha as file_sha

LABEL2ID = {"entailment": 0, "neutral": 1, "contradiction": 2}
ID2LABEL = {v: k for k, v in LABEL2ID.items()}


def load_prepared(path: Path) -> tuple[list[dict], list[dict], dict]:
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    if manifest.get(
        "status"
    ) != "pilot_prepared_with_unresolved_family_alignment" or not manifest.get("pilot_only"):
        raise ValueError("Prepared dataset missing a valid pilot status")
    results = []
    for split in ("train", "validation"):
        filepath = path / manifest["splits"][split]["path"]
        if file_sha(filepath) != manifest["splits"][split]["sha256"]:
            raise ValueError(f"Prepared {split} data changed since manifest")
        rows = [
            json.loads(line)
            for line in filepath.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if not rows or len(rows) != manifest["splits"][split]["rows"]:
            raise ValueError(f"{split} row count mismatch")
        if any(
            row.get("split") != split
            or row.get("language") not in ("kn", "hi")
            or row.get("label") not in (0, 1, 2)
            or not row.get("premise")
            or not row.get("hypothesis")
            for row in rows
        ):
            raise ValueError(f"Invalid {split} examples")
        results.append(rows)
    train, validation = results
    groups_train = {r["source_family_proxy"] for r in train}
    groups_val = {r["source_family_proxy"] for r in validation}
    if groups_train & groups_val:
        raise ValueError("Source family proxies overlap train vs validation")
    return train, validation, manifest


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--prepared", type=Path, default=Path("training_data/prepared"))
    p.add_argument("--base", type=Path, default=Path("model/base"))
    p.add_argument("--config", type=Path, default=Path("config/pilot.json"))
    p.add_argument("--output", type=Path, default=Path("results/lora_pilot"))
    p.add_argument(
        "--smoke", action="store_true", help="Two optimizer steps on small real verified subset"
    )
    p.add_argument(
        "--resume", type=Path, help="An existing Trainer checkpoint in same experiment directory"
    )
    a = p.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    if cfg.get("label2id") != LABEL2ID or cfg.get("max_length", 0) > 512:
        raise ValueError("Unexpected label mapping or sequence length")
    verify_base(a.base)
    train_rows, val_rows, manifest = load_prepared(a.prepared)
    import torch

    if not torch.cuda.is_available():
        raise SystemExit(
            "NO CUDA GPU available to this Python interpreter; cannot fine-tune on CPU here."
        )
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        TrainingArguments,
        Trainer,
        TrainerCallback,
        DataCollatorWithPadding,
    )
    from peft import LoraConfig, TaskType, get_peft_model
    from sklearn.metrics import accuracy_score, f1_score, recall_score

    torch.manual_seed(int(cfg["seed"]))
    np.random.seed(int(cfg["seed"]))
    random.seed(int(cfg["seed"]))
    a.output.mkdir(parents=True, exist_ok=True)
    if a.output.resolve() == a.base.resolve() or a.output.resolve().is_relative_to(
        a.base.resolve()
    ):
        raise ValueError("Refusing to overwrite baseline model")
    tokenizer = AutoTokenizer.from_pretrained(
        a.base, local_files_only=True, trust_remote_code=False, use_fast=True
    )
    model = AutoModelForSequenceClassification.from_pretrained(
        a.base,
        local_files_only=True,
        use_safetensors=True,
        trust_remote_code=False,
        torch_dtype=torch.float16,
    )
    if dict(model.config.id2label) != ID2LABEL or dict(model.config.label2id) != LABEL2ID:
        raise ValueError("Checkpoint label mapping does not match recovered M5 model")
    actual_module_names = {
        name.rsplit(".", 1)[-1]
        for name, module in model.named_modules()
        if isinstance(module, torch.nn.Linear)
    }
    if not {"query_proj", "value_proj", "classifier"}.issubset(actual_module_names):
        raise ValueError(
            f"Unexpected mDeBERTa layer names; LoRA targets must be re-inspected: {actual_module_names}"
        )
    # PEFT will keep classification head in a separately saved trainable module.
    model = get_peft_model(
        model,
        LoraConfig(
            task_type=TaskType.SEQ_CLS,
            r=int(cfg["lora_rank"]),
            lora_alpha=int(cfg["lora_alpha"]),
            lora_dropout=float(cfg["lora_dropout"]),
            target_modules=["query_proj", "value_proj"],
            modules_to_save=["classifier", "pooler"],
        ),
    )
    # AMP scales gradients on FP32 master parameters, including the saved task head.
    for param in model.parameters():
        if param.requires_grad and param.dtype != torch.float32:
            param.data = param.data.float()
    model.config.use_cache = False
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    if not trainable:
        raise ValueError("No trainable model parameters!")
    print(f"Trainable parameters: {trainable:,}; GPU: {torch.cuda.get_device_name(0)}")
    if a.smoke:
        # An entire shuffled pass over the same number of rows as two accumulated updates.
        per_language = int(cfg["batch_size"]) * int(cfg["grad_accumulation"])
        train_rows = [
            row
            for lang in ("kn", "hi")
            for row in [r for r in train_rows if r["language"] == lang][:per_language]
        ]
        if Counter(r["language"] for r in train_rows) != {"kn": per_language, "hi": per_language}:
            raise ValueError("Insufficient bilingual training rows for two smoke updates")

    class PairData(torch.utils.data.Dataset):
        def __init__(self, records: list[dict]):
            self.records = records

        def __len__(self):
            return len(self.records)

        def __getitem__(self, i):
            r = self.records[i]
            token = tokenizer(
                r["premise"], r["hypothesis"], truncation=True, max_length=int(cfg["max_length"])
            )
            token["labels"] = int(r["label"])
            return token

    kwargs = dict(
        output_dir=str(a.output / "trainer"),
        seed=int(cfg["seed"]),
        data_seed=int(cfg["seed"]),
        per_device_train_batch_size=int(cfg["batch_size"]),
        per_device_eval_batch_size=int(cfg["eval_batch_size"]),
        gradient_accumulation_steps=int(cfg["grad_accumulation"]),
        learning_rate=float(cfg["learning_rate"]),
        num_train_epochs=float(cfg["epochs"]),
        weight_decay=float(cfg.get("weight_decay", 0)),
        fp16=True,
        bf16=False,
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={"use_reentrant": False},
        logging_nan_inf_filter=False,
        dataloader_num_workers=0,
        optim="adamw_torch",
        save_total_limit=2,
        save_strategy="steps",
        eval_strategy="no" if a.smoke else "steps",
        eval_steps=1250,
        logging_steps=1 if a.smoke else 20,
        logging_strategy="steps",
        report_to="none",
        disable_tqdm=True,
        remove_unused_columns=False,
        label_names=["labels"],
        load_best_model_at_end=not a.smoke,
        metric_for_best_model="min_language_accuracy" if not a.smoke else None,
        greater_is_better=True if not a.smoke else None,
        max_steps=2 if a.smoke else -1,
        save_steps=2 if a.smoke else 1250,
        save_safetensors=True,
    )
    args = TrainingArguments(**kwargs)

    def compute_metrics(e):
        preds = np.argmax(e.predictions, axis=-1)
        labels = e.label_ids
        languages = np.array([row["language"] for row in val_rows])
        assert np.array_equal(labels, [row["label"] for row in val_rows])
        scores = {
            lang: float(accuracy_score(labels[languages == lang], preds[languages == lang]))
            for lang in ("kn", "hi")
        }
        return {
            "accuracy_kn": scores["kn"],
            "accuracy_hi": scores["hi"],
            "min_language_accuracy": min(scores.values()),
            "accuracy": float(accuracy_score(labels, preds)),
            "macro_f1": float(
                f1_score(labels, preds, labels=[0, 1, 2], average="macro", zero_division=0)
            ),
            "neutral_recall": float(
                recall_score(labels, preds, labels=[1], average="macro", zero_division=0)
            ),
        }

    class CheckedTrainer(Trainer):
        train_records_seen = 0

        def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
            result = super().compute_loss(model, inputs, return_outputs=return_outputs, **kwargs)
            loss = result[0] if return_outputs else result
            if not torch.isfinite(loss.detach()).all().item():
                raise FloatingPointError(
                    f"Nonfinite raw loss at Trainer step {self.state.global_step}"
                )
            if model.training:
                self.train_records_seen += int(inputs["input_ids"].shape[0])
            return result

    class OptimizerAudit(TrainerCallback):
        def __init__(self):
            self.updated = 0
            self.skipped = []

        def on_train_begin(self, args, state, control, **kwargs):
            self.start_step = state.global_step

        def on_optimizer_step(self, args, state, control, **kwargs):
            if trainer.accelerator.optimizer_step_was_skipped:
                self.skipped.append(state.global_step + 1)
                print(f"AMP skipped optimizer step {self.skipped[-1]}", flush=True)
            else:
                self.updated += 1

    audit = OptimizerAudit()
    trainer = CheckedTrainer(
        model=model,
        args=args,
        train_dataset=PairData(train_rows),
        eval_dataset=PairData(val_rows) if not a.smoke else None,
        data_collator=DataCollatorWithPadding(tokenizer, pad_to_multiple_of=8),
        compute_metrics=compute_metrics if not a.smoke else None,
        callbacks=[audit],
    )
    # DeBERTa returns mean cross-entropy for a microbatch. Trainer 4.51.3 divides
    # it once by the accumulation count before Accelerate's backward call.
    trainer.model_accepts_loss_kwargs = False
    if trainer.accelerator.gradient_accumulation_steps != 1:
        raise RuntimeError("Unexpected additional loss normalization by Accelerate")
    # The first laptop smoke run overflowed at the default FP16 scale of 65536.
    # Keep dynamic scaling active and begin at the same lower scale for both runs.
    initial_loss_scale = 256.0
    scaler = trainer.accelerator.scaler
    if scaler is None:
        raise RuntimeError("The FP16 pilot requires an active gradient scaler")
    scaling_state = scaler.state_dict()
    scaling_state["scale"] = initial_loss_scale
    scaler.load_state_dict(scaling_state)
    metrics = trainer.train(resume_from_checkpoint=str(a.resume) if a.resume else None).metrics
    if not all(np.isfinite(v) for k, v in metrics.items() if isinstance(v, (int, float))):
        raise ValueError("Nonfinite training metrics; discard checkpoint")
    if (
        audit.updated < 1
        or audit.updated + len(audit.skipped) != trainer.state.global_step - audit.start_step
    ):
        raise RuntimeError("Optimizer-update audit did not match executed steps")
    if a.smoke and (audit.updated != 2 or trainer.train_records_seen != len(train_rows)):
        raise RuntimeError(
            f"Smoke requires two real updates and one pass over {len(train_rows)} records; "
            f"observed {audit.updated} updates, skips {audit.skipped}, "
            f"{trainer.train_records_seen} records"
        )
    adapter_dir = a.output / "adapter"
    trainer.save_model(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    training_manifest = {
        "status": "smoke_optimizer_steps_completed"
        if a.smoke
        else "fine_tuning_pilot_completed_unverified_test",
        "model_base": cfg["base_model"],
        "model_revision": cfg["base_revision"],
        "dataset_revision": cfg["dataset_revision"],
        "dataset_manifest_sha256": file_sha(a.prepared / "manifest.json"),
        "base_checkpoint_verified": True,
        "trained_is_lora": True,
        "trained_steps": trainer.state.global_step,
        "selected_checkpoint": trainer.state.best_model_checkpoint,
        "best_metric": trainer.state.best_metric,
        "optimizer_updates_this_invocation": audit.updated,
        "amp_skipped_step_numbers": audit.skipped,
        "fp16_initial_loss_scale": initial_loss_scale,
        "fp16_final_loss_scale": scaler.get_scale(),
        "training_records_seen_this_invocation": trainer.train_records_seen,
        "trainable_parameters": trainable,
        "hardware": torch.cuda.get_device_name(0),
        "peak_gpu_reserved_gb": torch.cuda.max_memory_reserved() / 2**30,
        "torch_version": torch.__version__,
        "python": platform.python_version(),
        "utc": datetime.now(timezone.utc).isoformat(),
        "train_metrics": metrics,
        "unresolved_source_family_alignment": True,
        "adapter_file_sha256": {
            file.name: file_sha(file) for file in adapter_dir.glob("*.safetensors")
        },
    }
    if a.smoke:
        from verify_smoke import probe_logits

        training_manifest["smoke_train_language_counts"] = dict(
            Counter(r["language"] for r in train_rows)
        )
        training_manifest["probe_max_length"] = int(cfg["max_length"])
        training_manifest["validation_probe_before_reload"] = probe_logits(
            model, tokenizer, val_rows, int(cfg["max_length"])
        )
    (a.output / "training_manifest.json").write_text(
        json.dumps(training_manifest, indent=2, default=str) + "\n", encoding="utf-8"
    )
    (a.output / "training_history.json").write_text(
        json.dumps(trainer.state.log_history, indent=2, default=str) + "\n", encoding="utf-8"
    )
    print(json.dumps(training_manifest, indent=2, default=str))


if __name__ == "__main__":
    main()
