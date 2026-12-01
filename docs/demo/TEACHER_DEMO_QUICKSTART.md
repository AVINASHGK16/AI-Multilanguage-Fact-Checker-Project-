# AIML-24 — Teacher presentation quick guide

This page is a live demonstration of an **experimental multilingual evidence retrieval and natural-language-inference pipeline**, **not an automated true/false checker**.

## 30-second explanation

1. The user enters a claim in Kannada, Hindi or English. fastText handles **language detection** separately.
2. BM25 + the pinned multilingual E5 model retrieve passages. RRF combines the two rankings.
3. The admitted-source manifest, retained capture hash, exact passage lineage, and temporal rules determine **eligibility**. An authentic source is not necessarily relevant or up-to-date.
4. Eligible passages go to mDeBERTa NLI as **premise**; the claim is the **hypothesis**. Output: **entailment**, **contradiction**, or **neutral**. Model scores are not fact-verdict probabilities.
5. React shows citations, original excerpts, ranks, provenance, NLI results and warnings. Outdated and pending evidence never enter the real-source NLI path.

## Fast demo on the machine with verified local model/capture files

The GitHub repository contains **code**, not private PIB captures, admission manifests or large E5/mDeBERTa weights. Those must already be available locally.

```powershell
git fetch origin
git switch main
git pull --ff-only origin main
# Set the paths to your EXISTING and VERIFIED local artifacts:
$env:PYTHONPATH = 'src'
$env:AIML24_M3_E2_CORPUS = 'C:\path\to\reviewed-manifest.json'
$env:AIML24_M3_E2_CAPTURE_ROOT = 'C:\path\to\local-capture-root'
$env:AIML24_E5_MODEL = 'C:\path\to\verified-multilingual-e5-small'
$env:AIML24_M5_PROJECT = 'C:\path\to\multilingual-nli'
$env:AIML24_M5_CHECKPOINT = 'C:\path\to\mdeberta-checkpoint'
$env:AIML24_FASTTEXT_MODEL = 'C:\path\to\lid.176.ftz'
# Use the local Python environment with installed API + torch/transformers deps:
python -m uvicorn aiml24.workbench.api:app --host 127.0.0.1 --port 8000
```

A separate PowerShell terminal:

```powershell
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **http://127.0.0.1:5173**, choose **Open live claim analysis**, and submit a claim about the **admitted NMMSS scholarship source** that is actually configured locally.

Walk through **the retrieved passage → publisher and URL → component ranks → provenance check → temporal eligibility → NLI relationship**. Explain that the older PIB passage may show a **superseded deadline** warning and be withheld from NLI.

## What to do if the live pipeline is unavailable

- **No E5 model:** show the explicit retrieval-unavailable state; do not claim a hybrid run occurred.
- **No admitted corpus:** show `corpus_not_ready`; no verified source is simulated.
- **No mDeBERTa model:** show `nli_unavailable`; do not fabricate a relation.
- **No laptop access to local model files:** show the merged UI, explain the data flow and refer to the documented earlier real-model tests, clearly separating those from a live demonstration.

## Scope and caveats to state to the teacher

- Only **two English PIB excerpts** were admitted in the pilot; this is not broad multilingual source coverage.
- **Three pending** source records remain excluded.
- The six RAG-7 review pairs have **no human relevance judgments**; accuracy of retrieval on real claims remains unvalidated.
- Date/amount/entity mismatches and irrelevant semantic candidates have been observed.
- Exact passage offsets refer to **Unicode characters in the retained excerpt**, not byte offsets into raw HTML.
- The source manifest and captures are mutable local artifacts; hashes alone don't prove publisher authority or factual truth.
- The UI deliberately shows **no final truth verdict**.

## Useful references

- `docs/experiments/rag-6-readiness.md`: verified local setup and diagnostics
- `docs/experiments/rag-7-multilingual-evaluation.md`: annotation and evaluation readiness
- `docs/experiments/rag-8-evidence-provenance.md`: provenance checks
- `PROJECT_GUIDE.md`, `ARCHITECTURE.md`: system design

**Never invent a live run, model result, admitted source, citation, or validated accuracy value for a presentation.**
