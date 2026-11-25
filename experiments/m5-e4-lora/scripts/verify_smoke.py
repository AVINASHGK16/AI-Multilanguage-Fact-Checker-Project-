"""Reload a smoke adapter in a fresh process and compare bilingual validation logits."""

import argparse
import json
from pathlib import Path


def probe_logits(model, tokenizer, validation, max_length):
    import torch

    rows = [next(row for row in validation if row["language"] == lang) for lang in ("kn", "hi")]
    tokens = tokenizer(
        [row["premise"] for row in rows],
        [row["hypothesis"] for row in rows],
        truncation=True,
        padding=True,
        max_length=max_length,
        return_tensors="pt",
    )
    model.eval()
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        logits = model(**tokens.to("cuda")).logits.float().cpu()
    if tuple(logits.shape) != (2, 3) or not torch.isfinite(logits).all().item():
        raise ValueError("Invalid bilingual smoke-probe logits")
    return [
        {"id": row["id"], "language": row["language"], "logits": values}
        for row, values in zip(rows, logits.tolist(), strict=True)
    ]


def main():
    import torch
    from peft import PeftModel
    from safetensors.torch import load_file
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from download_model import sha, verify
    from train_lora import load_prepared

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke-dir", type=Path, default=Path("results/smoke"))
    parser.add_argument("--prepared", type=Path, default=Path("training_data/prepared"))
    parser.add_argument("--base", type=Path, default=Path("model/base"))
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required to verify the smoke checkpoint")
    report = json.loads((args.smoke_dir / "training_manifest.json").read_text(encoding="utf-8"))
    if (
        report["status"] != "smoke_optimizer_steps_completed"
        or report["optimizer_updates_this_invocation"] != 2
        or report["amp_skipped_step_numbers"]
    ):
        raise ValueError("Smoke training did not record two successful updates")
    verify(args.base)
    if sha(args.prepared / "manifest.json") != report["dataset_manifest_sha256"]:
        raise ValueError("Prepared dataset manifest does not match the training run")
    _, validation, _ = load_prepared(args.prepared)
    adapter = args.smoke_dir / "adapter"
    weights = adapter / "adapter_model.safetensors"
    if sha(weights) != report["adapter_file_sha256"][weights.name]:
        raise ValueError("Smoke weights differ from the saved training manifest")
    state = load_file(str(weights), device="cpu")
    if not all(torch.isfinite(t).all().item() for t in state.values()):
        raise ValueError("Nonfinite saved checkpoint weights")
    expected_layers = json.loads((args.base / "config.json").read_text(encoding="utf-8"))[
        "num_hidden_layers"
    ]
    # PEFT initializes each LoRA B matrix to zero. Confirm an update in every target.
    for target in ("query_proj", "value_proj"):
        matrices = [v for k, v in state.items() if k.endswith(f".{target}.lora_B.weight")]
        if len(matrices) != expected_layers or not all(
            torch.count_nonzero(m).item() for m in matrices
        ):
            raise ValueError(f"Missing or unchanged LoRA B matrix for {target}")
    for key in ("classifier.weight", "classifier.bias", "pooler.dense.weight", "pooler.dense.bias"):
        if not any(name.endswith("." + key) for name in state):
            raise ValueError(f"Checkpoint missing {key}")
    base = AutoModelForSequenceClassification.from_pretrained(
        args.base,
        local_files_only=True,
        trust_remote_code=False,
        use_safetensors=True,
        torch_dtype=torch.float16,
    )
    model = PeftModel.from_pretrained(base, adapter, is_trainable=False, local_files_only=True).to(
        "cuda"
    )
    tokenizer = AutoTokenizer.from_pretrained(
        adapter, local_files_only=True, trust_remote_code=False
    )
    observed = probe_logits(model, tokenizer, validation, report["probe_max_length"])
    original = report["validation_probe_before_reload"]
    if [(r["id"], r["language"]) for r in original] != [(r["id"], r["language"]) for r in observed]:
        raise ValueError("Bilingual validation probe IDs changed")
    before = torch.tensor([r["logits"] for r in original])
    after = torch.tensor([r["logits"] for r in observed])
    torch.testing.assert_close(after, before, rtol=2e-3, atol=1e-2)
    result = {
        "passed": True,
        "adapter_sha256": sha(weights),
        "optimizer_updates": report["optimizer_updates_this_invocation"],
        "nonzero_lora_B_matrices": 2 * expected_layers,
        "validation_probe_after_reload": observed,
        "max_absolute_logit_difference": (after - before).abs().max().item(),
        "logit_tolerance": {"rtol": 2e-3, "atol": 1e-2},
    }
    (args.smoke_dir / "reload_verification.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
