# M2-C design: Explicit user-submitted claim intake

**Status:** M2-C1 implements the API portion of this design. No classifier, retrieval, or
verification implementation is introduced.

## Goal

M2-C lets a user explicitly submit the text they want examined as a claim. This is distinct
from automatically deciding whether arbitrary prose is claim-like. An explicit submission may
move to later processing when it is non-empty and within input limits; it must not be rejected
solely because M2-B Candidate B classified it as subjective, a request, or uncertain.

## Proposed contract

| Field | Purpose |
| --- | --- |
| `submission_id` | Stable identifier for later traceability. |
| `raw_statement` | Exact submitted text, preserved unchanged. |
| `received_at` | UTC intake timestamp. |
| `status` | `accepted_for_later_processing`; never a truth verdict. |
| `persistence` | `not_persisted` in M2-C1; never a durable-acceptance claim. |
| `checkability_annotation` | Future optional experimental metadata only; never an acceptance gate. |

M2-C1 exposes `POST /api/v1/claims` with the implemented request/response details in the
[M2-C1 API record](../experiments/m2-c1-explicit-claim-intake.md). The contract intentionally
excludes a verdict, evidence, retrieval status, truth score, source ranking, or language-based
acceptance rule.

## Flow

```text
User explicitly submits text
  -> preserve raw text and validate only structural limits
  -> accept for later evidence-oriented processing
  -> optionally attach M2-B observation as non-blocking metadata
  -> later claim decomposition / retrieval / verification (not M2-C)
```

For example, `I think Bengaluru is beautiful.` can be submitted and retained even though it may
ultimately be unsuitable for evidence verification. The system should later explain that scope or
abstain; it must not silently turn Candidate B's experimental label into a rejection.

## Open decisions before implementation

- Define input-size, duplicate, privacy, retention, and redaction policy.
- Decide whether one submission may contain multiple claims and how the UI obtains user intent.
- Define user-visible language for non-verifiable or subjective submissions without asserting truth.
- Specify the contract version and links to later claim decomposition/evidence identifiers.
- Obtain product approval before adding an endpoint or UI workflow.
