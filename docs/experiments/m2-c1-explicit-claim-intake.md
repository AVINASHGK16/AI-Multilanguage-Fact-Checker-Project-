# M2-C1: Explicit claim intake

**Status:** Implemented local API milestone. Accepted submissions are acknowledged in-process only;
they are not persisted and are lost on restart.

## Public API contract

`POST /api/v1/claims`

Request body:

```json
{"statement":"ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ಹೊಸ ಯೋಜನೆಯನ್ನು ಪ್ರಾರಂಭಿಸಿತು."}
```

`statement` is required, must be a JSON string with 1–5,000 Unicode characters, and must contain
at least one non-whitespace character. It is never trimmed, translated, normalized, or rewritten.
Malformed JSON, wrong types, missing/extra fields, blank statements, and oversized statements
receive FastAPI's validation response (`422`).

Successful response (`201`):

```json
{
  "submission_id":"UUID",
  "raw_statement":"ಕರ್ನಾಟಕ ಸರ್ಕಾರವು ಹೊಸ ಯೋಜನೆಯನ್ನು ಪ್ರಾರಂಭಿಸಿತು.",
  "received_at":"UTC ISO-8601 timestamp",
  "accepted":true,
  "status":"accepted_for_later_processing",
  "persistence":"not_persisted"
}
```

Every successful request receives a new acknowledgement ID, including identical duplicate requests.
There is no database, repository, disk write, queue, or in-memory collection. The endpoint does
not claim durable acceptance; a new application instance has no record of prior acknowledgements.

## M2-B isolation

The intake service does not import or call M2-B Candidate A/B. A subjective statement such as
`I think Bengaluru is beautiful.` and an uncertain statement are structurally accepted just like
any other valid explicit submission. Intake acceptance means only that text was accepted for a
future stage; it does not classify truth, extract entities, retrieve evidence, or verify a claim.

## Tests and limitations

Tests cover English, Hindi, Kannada, mixed-language input, exact preservation, blank/invalid and
oversized bodies, malformed JSON, duplicate acknowledgements, UUID/timestamp fields, process
restart behavior, and M2-B isolation. Authentication, persistence, rate limiting, privacy/retention
policy, duplicate detection, frontend intake UI, multi-claim decomposition, retrieval, and
verification remain out of scope.
