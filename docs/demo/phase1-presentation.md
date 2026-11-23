# Phase 1 presentation runbook

## Start locally

From the AIML-24 worktree, use the M5 environment because it contains the recovered local
mDeBERTa CPU dependencies:

```powershell
$env:PYTHONPATH = "src"
$env:AIML24_M5_PROJECT = "C:\Users\g\Documents\Codex\2026-11-18\multilingual-nli"
$env:AIML24_M5_CHECKPOINT = "C:\Users\g\Documents\Codex\2026-11-18\multilingual-nli\checkpoints\mdeberta"
C:\Users\g\Documents\Codex\2026-11-18\multilingual-nli\.venv\Scripts\python.exe -m uvicorn aiml24.workbench.api:app --port 8000
```

In another terminal:

```powershell
cd frontend
npm run dev
```

Open the Vite URL shown in the terminal. The development proxy routes `/api` to FastAPI.

## Demonstration sequence

1. Use **Analysis** with `ಬೆಂಗಳೂರು Metro scheme ಇಂದು ಮುಚ್ಚಿಲ್ಲ.` to show the sentence-level
   fastText experiment and script spans. Its score is uncalibrated and script diversity is not
   confirmation of language mixing.
2. Use **Claim intake** with a Kannada, Hindi, or English statement to demonstrate exact Unicode
   preservation and the non-persistent acknowledgement.
3. Use **Claim analysis** with the same statement. It correctly shows *Real-source analysis
   unavailable* while the real PIB corpus has zero independently admitted sources.
4. Use **Experimental NLI sandbox** with user-provided text. This is separate from retrieval and
   makes no evidence-admission or factual-verdict claim.

## Observed model smoke result

On 2026-11-23, the recovered local CPU checkpoint completed a direct adapter invocation:

- Evidence: `The student is eligible.`
- Claim: `A student is eligible.`
- Relation: `entailment`
- Raw scores: entailment `0.9953030194638299`, neutral `0.00430041604343744`, contradiction
  `0.00039656449273261775`
- Model: `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`, revision
  `8adb042d524ecd5c26d3e3ba0e3fbcf7e2d0864c`
- Cold load plus inference: `22.986 s`

These are raw model scores, not calibrated probabilities. The sandbox should display actual output
even when it differs from the illustrative expectation.

## Feature status

| Feature | Status | Presentation wording |
| --- | --- | --- |
| Claim intake | Working | Exact text acknowledged; not persisted. |
| Unicode/script/fastText experiments | Experimental | Sentence-level model output, not verified language understanding. |
| Synthetic lexical retrieval | Experimental | Synthetic records only; no real-world citation or truth conclusion. |
| Real-source claim analysis | Blocked by data admission | No independently admitted PIB corpus is configured. |
| M4 evidence assessment | Working, bounded | Processing readiness only, not factual evaluation. |
| Experimental NLI sandbox | Working when local checkpoint is configured | User-provided evidence is unverified; no verdict. |

## Source-admission limitation

All retained PIB records remain `pending_human_review`. Do not configure them as admitted, do not
present them as verified evidence, and do not use the sandbox to bypass source admission.
