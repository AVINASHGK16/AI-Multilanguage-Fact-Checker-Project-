# M5-E4 multilingual NLI training

This experiment fine-tunes a LoRA adapter for three-way inference over an evidence passage and a claim. Training used 20,000 Kannada and 20,000 Hindi examples from IndicXNLI. The original mDeBERTa checkpoint supplies the frozen base weights and tokenizer. The trained adapter and classification head are in `checkpoint/`.

## Results

| Language | Base accuracy | Adapter accuracy | Base macro-F1 | Adapter macro-F1 |
| --- | ---: | ---: | ---: | ---: |
| Kannada | 77.00% | 78.33% | 0.7705 | 0.7835 |
| Hindi | 79.00% | 78.67% | 0.7912 | 0.7868 |
| English | 87.67% | 87.33% | 0.8771 | 0.8735 |

Each language had 300 frozen M5-E2 test examples. Both models used the same 128-token limit. The joint 80% target remains unmet. Translations can share a source and the team had evaluated this benchmark previously. The experiment does not establish performance on independently reviewed native claims.

The RTX 4060 Laptop GPU completed 5,000 optimizer updates in 664 seconds, including validation. Four checkpoints were compared on 300 validation examples per training language. Step 2,500 had the highest score for the lower-scoring language, with 75.67% Kannada and 77.00% Hindi accuracy. Exact revisions, metrics, split hashes, training history and environment versions are in `reports/`.

## Load the adapter

Run from this directory with the packages in `requirements.txt` and a compatible PyTorch build. The input order is evidence, then claim.

```python
import torch
from peft import PeftModel
from transformers import AutoModelForSequenceClassification, AutoTokenizer

model_id = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"
revision = "8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c"
tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
base = AutoModelForSequenceClassification.from_pretrained(model_id, revision=revision)
model = PeftModel.from_pretrained(base, "checkpoint").eval()
tokens = tokenizer(
    "The library opens at nine.",
    "The library opens at noon.",
    truncation=True,
    max_length=128,
    return_tensors="pt",
)
with torch.inference_mode():
    label = model(**tokens).logits.argmax(-1).item()
print(base.config.id2label[label])
```

## Reproduce the experiment

Use a Python 3.12 virtual environment with CUDA-enabled PyTorch. The recorded run used PyTorch 2.11.0+cu128. Place the team's original frozen benchmark in `frozen/m5_e2_frozen_xnli_indicxnli.jsonl`. The preparation and evaluation scripts verify its checksum. Review the IndicXNLI research terms before downloading. [Dataset card](https://huggingface.co/datasets/Divyanshu/indicxnli)

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/download_model.py
python scripts/download_data.py --acknowledge-research-license
$frozen = 'frozen/m5_e2_frozen_xnli_indicxnli.jsonl'
python scripts/prepare_data.py --frozen $frozen --acknowledge-unresolved-source-family-risk
python scripts/train_lora.py --smoke --output results/smoke
python scripts/verify_smoke.py --smoke-dir results/smoke
python scripts/train_lora.py --output results/lora_pilot
python scripts/evaluate_frozen.py --frozen $frozen --adapter results/lora_pilot/adapter --output results/test_finetuned
python scripts/evaluate_frozen.py --frozen $frozen --output results/test_baseline_same_policy
```

The preparer groups translations by aligned row position and checks normalized premises and pairs for overlap. IndicXNLI does not supply original translation-family IDs, so the grouping is approximate.
