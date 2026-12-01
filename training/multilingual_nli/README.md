# AIML-24 — Multilingual NLI training and evaluation

This directory provides a **local research environment** for the existing mDeBERTa evidence-to-claim
NLI stage. It does **not** independently train a fact-verdict classifier, admit PIB sources, prove
multilingual retrieval relevance, or assign true/false labels.

## Training is currently blocked

The trainer requires `--frozen-test` pointing to the unmodified 900-row M5-E2 fixture;
its SHA-256 and count, IDs, group IDs and normalized exact text are checked before model loading.
These checks do not identify all translated or paraphrased overlaps. Training then stops
unconditionally: independent source-family verification and rights clearance are not yet available.
The risk acknowledgment flag cannot bypass this block. Do not run the trainer for smoke or full training
until those requirements are implemented and actually verified. See `data-provenance-review.md`.

## 1. Required environment

Use Python 3.12 and a compatible CUDA-capable NVIDIA computer for training. Create a fresh
venv and install **CUDA-enabled PyTorch from the official selector** before installing these
requirements. The default CPU environment may run evaluation but not LoRA training.

```powershell
py -3.12 -m venv .venv-nli
$python = ".\.venv-nli\Scripts\python.exe"
& $python -m pip install --upgrade pip
# Install the appropriate CUDA PyTorch from https://pytorch.org/get-started/locally/
& $python -m pip install -r training\multilingual_nli\requirements.txt
& $python -m pip check
& $python -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

Use the **existing locally verified** original mDeBERTa snapshot (no runtime model downloads).
The known baseline is `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli` at
`8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c`; check local artifact hashes using the
original M5 manifest before proceeding. The original model `id2label` order is
`entailment, neutral, contradiction` (0,1,2).

Training requires labeled, licensed data, not the five admission-manifest excerpts. Do not train
on unreviewed PIB passages or any material from frozen dev/test splits. The previously prepared
M5-E4 IndicXNLI research pilot package is a separate, more restrictive data acquisition/split
pipeline. Use its pinned source provenance/checksum checks before converting any prepared data
to the JSONL schema below.

## 2. Local JSONL dataset contract

Each line must be an object, UTF-8 encoded. Do **not** supply ground-truth facts unless there is
an actual human review. `premise` is the evidence and `hypothesis` is the claim.

```json
{"id":"example-001","language":"hi","premise":"Source evidence text","hypothesis":"User claim text","label":"neutral","family_id":"source-family-001","split":"train","review_status":"accepted"}
```

Supported `language`: `en`, `hi`, `kn`. Supported `label`: `entailment`,
`neutral`, `contradiction`. Split files must contain only their declared split:
`train`, `validation`, or `test`. All translations, paraphrases and related
source passages must share the same `family_id` and must not cross splits.
Review acceptance must reflect actual human review; it cannot be self-declared without evidence.

When experimenting on licensed **translated** IndicXNLI pilot data, use
`"dataset_type":"translated_pilot"` instead of claiming human review. Training on these
records additionally requires `--acknowledge-translated-pilot-risk`; this does not cure
cross-language source-family uncertainty or upstream pretraining contamination.

Files with personal data, raw dataset files, weights and training outputs must remain local
and uncommitted. Add them to your local ignore rules.

## 3. CUDA smoke → pilot training (blocked pending review)

```powershell
& $python training\multilingual_nli\train.py --train "C:\data\aiml24\train.jsonl" --validation "C:\data\aiml24\validation.jsonl" --frozen-test "C:\data\aiml24\m5_e2_frozen_xnli_indicxnli.jsonl" --model "C:\models\mdeberta-verified" --output "C:\runs\aiml24-smoke" --smoke
```

Only after CUDA smoke is successful:

```powershell
& $python training\multilingual_nli\train.py --train "C:\data\aiml24\train.jsonl" --validation "C:\data\aiml24\validation.jsonl" --frozen-test "C:\data\aiml24\m5_e2_frozen_xnli_indicxnli.jsonl" --model "C:\models\mdeberta-verified" --output "C:\runs\aiml24-pilot"
```

Add `--acknowledge-translated-pilot-risk` when appropriate. The smoke only verifies basic
CUDA LoRA execution; it is not a trained or validated model. Training runs save an experimental
LoRA adapter and a manifest, **not a new base model**. These commands do not run inside GitHub CI.

## 4. Separate evaluation with unchanged, hashed labels

Calculate the SHA-256 of the original validation or **frozen test** JSONL and supply that exact
hash to the CLI. Run the baseline and adapter using **identical preprocessing and max length**.

```powershell
$labels = "C:\data\aiml24\validation.jsonl"
$sha = (Get-FileHash $labels -Algorithm SHA256).Hash.ToLower()
& $python training\multilingual_nli\evaluate.py --labels $labels --split validation --model "C:\models\mdeberta-verified" --expected-labels-sha256 $sha --output "C:\runs\baseline-validation"
& $python training\multilingual_nli\evaluate.py --labels $labels --split validation --model "C:\models\mdeberta-verified" --adapter "C:\runs\aiml24-pilot\adapter" --expected-labels-sha256 $sha --output "C:\runs\pilot-validation"
```

Do not adjust hyperparameters after inspecting the frozen test results. Report actual
per-language counts, accuracy, macro F1, neutral recall, contradiction recall and confusion
matrix, as well as wrong-scheme/mismatched-date and no-relevant-evidence behavior **in the
separate RAG/end-to-end evaluation**. NLI benchmark accuracy is not fact-checking accuracy.

## 5. Regression checklist

- English NMMSS ₹12,000: admitted source may reach NLI.
- Hindi PM Vidyalaxmi vs unrelated NMMSS: should return insufficient relevant evidence,
  **zero NLI calls**.
- Kannada NMMSS: preserve Unicode and explicit `claim_language=kn` end-to-end.
- If sources, model or relevance are unavailable, **abstain**, do not invent an entailment.
- Pending three Hindi/Kannada PIB sources remain excluded until their actual withdrawal,
  correction and supersession outcomes are documented.

These are engineering/test objectives, not claims of independently reviewed performance.

## 6. Live multilingual pipeline smoke (not a benchmark)

The local API + E5 + mDeBERTa + retained, admitted PIB captures must be configured before this
run. The Python process must have the project's API dependencies plus the separately installed
local NLI and E5 runtime dependencies. The script neither downloads weights nor admits sources.

```powershell
$env:PYTHONPATH = "src"
$env:AIML24_M3_E2_CORPUS = "C:\path\to\pib9-reviewed-corpus-v1.json"
$env:AIML24_M3_E2_CAPTURE_ROOT = "C:\path\to\capture-root"
$env:AIML24_E5_MODEL = "C:\path\to\verified-e5"
$env:AIML24_M5_PROJECT = "C:\path\to\multilingual-nli"
$env:AIML24_M5_CHECKPOINT = "C:\path\to\mdeberta-verified"
python scripts/run_multilingual_real_smoke.py --output "C:\runs\multilingual-smoke.json"
```

The script uses actual model outputs for the English NMMSS, Hindi PM Vidyalaxmi and Kannada NMMSS
claims. It fails if the previously observed English NMMSS entailment disappears, if an unrelated
NMMSS passage reaches NLI for the Hindi PM Vidyalaxmi claim, if the input text changes, or if
configured retrieval/NLI fails. It never claims that three smoke probes measure accuracy.

The local model checksum manifest at `training/multilingual_nli/model_checksums.json` is checked
automatically by the train and evaluate commands before loading the pretrained model. Use only
the originally verified snapshot; the presence of files without a matching hash is insufficient.
