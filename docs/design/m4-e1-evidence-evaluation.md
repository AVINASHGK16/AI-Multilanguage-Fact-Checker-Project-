# M4-E1 — Evidence evaluation architecture

## What exists

M4-E1 adds a deterministic processing-readiness assessment. It does **not** decide whether a
claim is true, false, entailed, contradicted, or semantically relevant to a passage.

`assess_evidence(original_claim, candidate)` preserves the claim and exact retrieved excerpt,
then separately reports source provenance, excerpt integrity, temporal metadata, and the limited
meaning of a retrieval score. Its processing result is one of:

- `eligible_for_further_evaluation`: admitted/verified source, exact recorded excerpt, and known
  non-ambiguous publication date;
- `needs_review`: metadata or admission information is incomplete; or
- `excluded`: synthetic/withdrawn source, empty passage, or altered excerpt.

A positive Candidate A/B score is recorded as `lexical_candidate_only`; it never establishes
semantic relevance. A relevant-looking contradiction is deliberately passed onward without an
entailment/contradiction decision.

## Contract boundary

The existing `RetrievedEvidence` contract remains unchanged. It requires an HTTP URL and describes
evidence used later in the pipeline. M3-E1's `synthetic://` identifiers remain retrieval fixtures,
so M4-E1 accepts a separate internal `CandidatePassage` with a string source identifier and
admission metadata. This prevents pretending that synthetic records are eligible source evidence.

`NLIAdapter` is a typed Protocol. Its request contains original claim, exact evidence passage, and
known language metadata; its response describes relation, model scores, model ID/version, and an
inference status/error. `UnavailableNLIAdapter` returns an explicit unavailable status and no
relation or scores. It is not a fake classifier.

## M3-E2 integration blocker

When M3-E2 has an independently reviewed admitted source, its corpus-admission boundary can map
the approved record to `SourceRecord(ADMITTED_VERIFIED, ...)`, including its exact retained excerpt
and publication metadata. Pending, withdrawn, review-missing, or synthetic records remain
non-eligible. No PIB approval, raw capture, or admission decision is created by this milestone.
