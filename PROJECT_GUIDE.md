# AIML-24 Project Guide

RAG-8 adds [manifest-backed evidence provenance](docs/experiments/rag-8-evidence-provenance.md):
retained-excerpt coordinates and hashes are rechecked before NLI. Hashes do not verify factual truth.

RAG-7 adds a [multilingual retrieval review packet and evaluation protocol](docs/experiments/rag-7-multilingual-evaluation.md).
It contains no independently reviewed retrieval benchmark and does not establish an abstention policy.

## What this project is for

AIML-24 is the foundation for a fact-checking system that is designed to work with Kannada,
Hindi, and English. Its central rule is simple: a later verdict should be traceable to evidence,
and the system should be able to say "not enough evidence" instead of guessing.

The current Phase 1 workbench includes experimental normalization, language identification,
tokenization, BM25 and multilingual E5/RRF hybrid retrieval, source assessment and an optional local NLI adapter. It does not
issue factual verdicts. Earlier F1 sections below describe historical scope, not current status.

Real-source claim analysis uses `AIML24_M3_E2_CORPUS` for the reviewed manifest and
`AIML24_M3_E2_CAPTURE_ROOT` for retained captures. `AIML24_E5_MODEL` enables hybrid retrieval;
without it the configured real-source provider uses lexical BM25. Pending records are excluded; capture hashes and
exact excerpts are checked before retrieval. `AIML24_M5_PROJECT` and `AIML24_M5_CHECKPOINT` enable
the separate local NLI adapter. Missing approvals or artifacts produce explicit blocked states.
The first two PIB passages have maintainer review records in this worktree; the earlier deadline is
superseded and marked potentially outdated. Review records are not truth judgments.

## Current data flow

```text
Explicit claim -> admitted-source BM25 + E5/RRF -> M4 source and temporal assessment
               -> eligible evidence + claim -> optional mDeBERTa NLI (no verdict)
Workbench analysis separately exposes fastText and script detection.
```

The arrows include later stages; the implemented path stops at evidence readiness and optional NLI.
For example, a `RawInput` keeps submitted text exactly as it was received, while a future
`NormalizedInput` can record a separate derived form and every normalization step.

## Module guide

| Module | Why it exists | Current state |
| --- | --- | --- |
| `contracts` | Lets independent modules exchange predictable data. | Implemented; see [`models.py`](src/aiml24/contracts/models.py). |
| `input_understanding` | Preserve, normalize and identify language/script. | Experimental fastText, script detection and normalization. |
| `claim_processing` | Accept explicit user claims and investigate checkability. | Implemented intake; checkability remains experimental. |
| `retrieval` | Find candidate passages. | Experimental BM25, E5 and hybrid RRF; relevance is unverified. |
| `evidence_evaluation` | Assess provenance and temporal readiness; expose NLI boundary. | Implemented eligibility checks and optional experimental NLI. |
| `verification` | Will issue an evidence-linked verdict or abstain. | Placeholder only. |
| `explanation` | Will explain a verdict, limits, and citations. | Placeholder only. |
| `orchestration` | Coordinate the bounded pipeline. | Synchronous coordinator; no agent framework. |

## Technology stack

| Category | Selected for F1 | Experimental or deferred |
| --- | --- | --- |
| Runtime | Python 3.12 | Other runtimes |
| Dependency workflow | uv and [`uv.lock`](uv.lock) | Other package managers |
| Data validation | Pydantic contracts | Alternative schema libraries |
| Tests | pytest | Multilingual quality benchmark methodology |
| Quality checks | Ruff formatting/linting and mypy type checking | Alternative linters/type checkers |
| AI, retrieval, storage | Local experimental fastText, E5, BM25 and mDeBERTa | Translation, databases, vector stores, agents |

Python, uv, and pytest were explicitly authorized for Phase F1. Ruff, mypy, Hatchling, and
Pydantic are present implementation choices; they are recorded as provisional in
[`DECISION_LOG.md`](DECISION_LOG.md) unless explicitly approved later.

## Important concepts

| Term | Plain-English meaning | Example |
| --- | --- | --- |
| Contract | A shared promise about the fields and rules in a piece of data. | `VerificationResult` always includes a claim ID, verdict, rationale, and confidence. |
| Evidence-first | A conclusion must point to the evidence used, or abstain. | A result may be `insufficient_evidence`. |
| Raw input | The original text, unchanged. | Spaces, newlines, and script characters are retained. |
| Normalization | A separately recorded cleanup step that must not replace raw input. | A future step may record Unicode normalization. |
| Code-mixed text | Text containing more than one language or script. | `ಬೆಂಗಳೂರು Metro was not closed.` |

## Progress and next milestone

Phase F1 is complete. M1-E1 compares Unicode normalization and M1-E2 compares script detection
with a code-mixed token baseline. In M1-E3, the owner selected fastText as the initial
sentence-level language-ID model; it now runs alongside independent Unicode script spans but is
not approved for production. Read the [normalization record](docs/experiments/m1-e1-normalization.md),
[M1-E2 record](docs/experiments/m1-e2-code-mixed-language-identification.md), and
[M1-E3 record](docs/experiments/m1-e3-fasttext-language-identification.md). The next milestone is
an independently human-reviewed evaluation corpus and policy phase.

## Local experiment workbench

UI-1 is a local development workbench, not a fact-checking product. Run the API with
`uv run uvicorn aiml24.workbench.api:app --reload` and the React client with
`cd frontend; npm install; npm run dev`. Set `AIML24_FASTTEXT_MODEL` to a locally provisioned model
artifact to enable fastText; otherwise the UI displays the backend's unavailable-model error.
See the [UI-1 workbench record](docs/experiments/ui-1-workbench.md) for local testing and audit notes.

## M1-V1 demonstration readiness

The M1-V1 evaluation ran the real local fastText artifact against 100 developer-authored,
provisional cases without changing any algorithm. It supports only a narrow local demonstration:
native Kannada, Devanagari Hindi, English, and visibly mixed-script statements with clearly marked
sentence-level predictions. Romanized Kannada/Hindi had 0/12 provisional agreement and must be
excluded. Results, limitations, and the reproducible runner are in the
[M1-V1 readiness record](docs/experiments/m1-v1-readiness.md).

## M2-A tokenization experiment

M2-A compares a whitespace baseline with a structured Unicode-aware tokenizer. The local workbench
shows raw and normalized token coordinates separately; it does not claim cross-text offset mapping
or production language-aware tokenization. See the
[M2-A tokenization record](docs/experiments/m2-a-tokenization.md).

## M2-B claim checkability experiment

M2-B distinguishes a potentially evidence-checkable proposition from an opinion, request, or
uncertain text; it never determines truth. Its two deterministic candidates and provisional
Kannada/Hindi/English evaluation are recorded in the
[M2-B claim-detection record](docs/experiments/m2-b-claim-detection.md).

## M2-C explicit claim intake design

M2-C is designed around a user's explicit intent to submit text for later evidence work. M2-B's
experimental checkability label is not an intake gate. See the
[M2-C design](docs/design/m2-c-explicit-claim-intake.md) and
[M2-C1 API record](docs/experiments/m2-c1-explicit-claim-intake.md). Accepted API submissions are
explicitly non-durable until a persistence decision is approved.

## M3-E1 synthetic retrieval experiment

M3-E1 compares token overlap with a small in-process BM25 implementation over ten checked-in,
developer-authored synthetic passages. The workbench renders the returned IDs, excerpts and raw
scores with an explicit synthetic/unverified warning; it does not cite, verify, or judge anything.
The frozen provisional evaluation and its limits are in
[the M3-E1 record](docs/experiments/m3-e1-evidence-retrieval.md).

## M4-E1 evidence evaluation architecture

M4-E1 provides a deterministic provenance, excerpt-integrity, temporal-metadata, and readiness
boundary before any future NLI model. It does not infer truth, semantic relevance, entailment, or
contradiction. The NLI interface is model-independent and currently returns an explicit
unavailable state when no adapter is configured. Read the
[M4-E1 design record](docs/design/m4-e1-evidence-evaluation.md).

For detailed boundaries, read [`ARCHITECTURE.md`](ARCHITECTURE.md). For decision rationale, read
[`DECISION_LOG.md`](DECISION_LOG.md) and [`docs/adr/`](docs/adr/). For completed work, read
[`IMPLEMENTATION_LOG.md`](IMPLEMENTATION_LOG.md).
