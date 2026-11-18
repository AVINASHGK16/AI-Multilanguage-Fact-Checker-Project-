# AIML-24 Project Guide

## What this project is for

AIML-24 is the foundation for a fact-checking system that is designed to work with Kannada,
Hindi, and English. Its central rule is simple: a later verdict should be traceable to evidence,
and the system should be able to say "not enough evidence" instead of guessing.

This repository is at **Phase F1: foundation**. It has shared data contracts, test fixtures,
documentation, and quality checks. It does **not** yet normalize text, extract claims, search for
evidence, assess truth, call an LLM, or use an external service.

## Current data flow

```text
Raw input -> normalized input -> language result -> extracted claim
                                                    -> retrieved evidence -> verification result
```

The arrows describe the intended future flow. Only the versioned data shapes are implemented now.
For example, a `RawInput` keeps submitted text exactly as it was received, while a future
`NormalizedInput` can record a separate derived form and every normalization step.

## Module guide

| Module | Why it exists | Current state |
| --- | --- | --- |
| `contracts` | Lets independent modules exchange predictable data. | Implemented; see [`models.py`](src/aiml24/contracts/models.py). |
| `input_understanding` | Will preserve, normalize, and identify incoming language/script. | Placeholder only. |
| `claim_processing` | Will find statements that can be checked. | Placeholder only. |
| `retrieval` | Will locate possible supporting or contradicting sources. | Placeholder only. |
| `evidence_evaluation` | Will assess source relevance, provenance, and freshness. | Placeholder only. |
| `verification` | Will issue an evidence-linked verdict or abstain. | Placeholder only. |
| `explanation` | Will explain a verdict, limits, and citations. | Placeholder only. |
| `orchestration` | Will coordinate the bounded pipeline. | Placeholder only; no agent framework selected. |

## Technology stack

| Category | Selected for F1 | Experimental or deferred |
| --- | --- | --- |
| Runtime | Python 3.12 | Other runtimes |
| Dependency workflow | uv and [`uv.lock`](uv.lock) | Other package managers |
| Data validation | Pydantic contracts | Alternative schema libraries |
| Tests | pytest | Multilingual quality benchmark methodology |
| Quality checks | Ruff formatting/linting and mypy type checking | Alternative linters/type checkers |
| AI, retrieval, storage | None | Models, translation, search, databases, vector stores, agents |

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

Phase F1 is complete. Two isolated input-understanding experiments are also complete: M1-E1
compares Unicode NFC against Indic NLP Library normalization, and M1-E2 compares script detection
with a small code-mixed token baseline while recording fastText as unavailable (no model was
downloaded). Neither selected a production algorithm. Read the [normalization record](docs/experiments/m1-e1-normalization.md)
and [language-identification record](docs/experiments/m1-e2-code-mixed-language-identification.md).
The next proposed milestone is a separately authorized, human-reviewed evaluation corpus and
policy phase—not a model selection.

For detailed boundaries, read [`ARCHITECTURE.md`](ARCHITECTURE.md). For decision rationale, read
[`DECISION_LOG.md`](DECISION_LOG.md) and [`docs/adr/`](docs/adr/). For completed work, read
[`IMPLEMENTATION_LOG.md`](IMPLEMENTATION_LOG.md).
