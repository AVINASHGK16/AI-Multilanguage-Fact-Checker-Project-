# AIML-24 Architecture

## Status and scope

The current experimental architecture is a modular, multilingual,
evidence-first fact-checking system. Initial language scope is Kannada (`kn`), Hindi (`hi`), and
English (`en`). Tamil and Telugu are future candidates and have no implementation commitment.

The local workbench includes lexical retrieval and an optional NLI adapter. It has no truth verdict,
database, translation service, autonomous agent, or production deployment. Older F1 descriptions
below document historical scope.

The synchronous path is explicit claim intake → selected retrieval provider → M4 provenance,
integrity and temporal assessment → NLI only for eligible passages. Synthetic evidence never
qualifies as real evidence. PIB records require human admission and an intact local capture; lexical
scores do not establish semantic relevance. The local mDeBERTa adapter does not download a model.

## Module boundaries

```text
Raw input -> Input understanding -> Claim processing -> Retrieval
                                                    -> Evidence evaluation
                                                    -> Verification -> Explanation
                                                         ^
                                                   Orchestration
```

| Module | Responsibility | Explicitly out of scope in F1 |
| --- | --- | --- |
| `input_understanding` | Preserve raw input; later normalize and identify language/script | NLP implementation |
| `claim_processing` | Later identify candidate factual claims | Truth assessment |
| `retrieval` | Later acquire potential evidence | Search provider or vector store |
| `evidence_evaluation` | Later assess provenance, relevance, and freshness | Source ranking policy |
| `verification` | Later issue evidence-linked or abstaining verdicts | Model-backed inference |
| `explanation` | Later present verdicts, limits, and citations | Generated explanations |
| `orchestration` | Later coordinate a bounded pipeline | Autonomous/multi-agent behavior |

Each module communicates with versioned Pydantic contracts in `aiml24.contracts`. Raw text is
preserved exactly in `RawInput.text`; derived text belongs only in `NormalizedInput`.

## UI-1 local workbench

The React/Vite client calls only local FastAPI experiment routes. Request validation and CORS live
in `aiml24.workbench.api`; experiment algorithms and the explicit-claim intake service remain
outside HTTP routing. `POST /api/v1/claims` accepts a structurally valid explicit statement and
returns a non-durable acknowledgement. The workbench has no database, authentication, retrieval,
verdict, or model download capability and is not a fact-checking application. M3-E1 adds only a
local retrieval experiment over a checked-in synthetic corpus; it exposes exact excerpts and
synthetic identifiers but never makes them real citations, verified sources, or verdict evidence.

## Contract flow

`RawInput` establishes immutable submitted text. `NormalizedInput` retains both the raw and
derived forms with declared transformation steps. `LanguageIdentificationResult` records an
assessment rather than an accuracy guarantee. `ExtractedClaim` is a candidate claim, not a
verdict. `RetrievedEvidence` captures the exact excerpt and source used. `VerificationResult`
links the outcome to evidence identifiers and supports explicit abstention.

## M4-E1 evidence-evaluation boundary

M4-E1 adds a processing-readiness check before any future NLI call. It records source admission,
exact-excerpt integrity, and publication-time quality separately from lexical retrieval ranking.
The only outcomes are `eligible_for_further_evaluation`, `needs_review`, and `excluded`; none is a
truth or semantic-relevance verdict. M3-E1 synthetic `synthetic://` records remain excluded and
are not coerced into `RetrievedEvidence`, whose URL field deliberately requires HTTP(S).

`evidence_evaluation.NLIAdapter` is a Protocol for a future model adapter. No NLI model or
automated verification is included. M3-E2 can provide an eligible candidate only after its source
admission process independently records an approved source, exact retained excerpt, and usable
publication metadata.

## Compatibility and deployment constraints

- All source, test fixtures, logs, and future data stores must use UTF-8.
- Containers and deployment environments must include rendering support appropriate for Kannada,
  Devanagari, and Latin scripts; visual rendering requires separately validating fonts.
- Production must support CPU-only operation unless a GPU dependency is explicitly approved.
- Runtime, operating-system, locale, timezone, proxy, and outbound-network behavior must be
  tested before any deployment choice.
- User inputs and retrieved content may be sensitive. Retention, redaction, access control, and
  legal policy are unresolved and must precede production logging or data collection.

## Design constraints

The system must make source provenance and uncertainty visible. It must not treat language
identification confidence as an evaluation result, silently translate evidence, or state a
verdict as supported without traceable evidence. Framework, retrieval, and model selections are
intentionally deferred to experiments and explicit approval.
