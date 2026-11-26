# RAG-8: evidence lineage

The configured PIB provider re-reads the local admission manifest and source capture before each
eligible NLI handoff. It requires one admitted record for the parent ID, verifies the recorded
document identity, title, publisher, URL, date and temporal state, rechecks the capture SHA-256,
and verifies the exact retained excerpt is present in the UTF-8 capture. It then checks the
window's parent ID, retained-excerpt character coordinates, exact slice, SHA-256 and deterministic
window identity. Missing, changed or unverifiable lineage is excluded before NLI. Pending or
withdrawn admission never becomes eligible merely because a hash matches. M4's temporal checks
remain independent: the historical deadline notice is held for review.

The API adds document ID, title, relative capture reference and SHA-256, admission/parent excerpt
ID and parent excerpt SHA-256, window ID and SHA-256, and `retained_excerpt_characters` coordinates.
The assessment includes `provenance_verification` separately from source admission, temporal
readiness, retrieval relevance and NLI relation. Hybrid relevance is marked as an unverified
hybrid retrieval signal. The workbench exposes these fields under evidence provenance details and
warns when they are missing or unverified. The existing response fields remain available.

The existing extraction check establishes that the retained excerpt occurs in the hash-identified
capture; it does not establish a unique raw-HTML position. Several excerpts occur more than once
in the HTML. No raw HTML offset is claimed. Python string offsets refer to Unicode code points in
the retained excerpt; they are not byte or JavaScript UTF-16 offsets. Hashes identify bytes, not
publisher authority or factual truth. Human admission and publisher verification remain separate.
Manifest and capture files are local and mutable; re-verification is point-in-time and is not a
cryptographic signature or a guarantee against changes after the check. Synthetic and legacy
providers without complete manifest-backed lineage cannot become eligible for real-source NLI.
The configured manifest is a trust boundary: these checks cannot independently authenticate a
human reviewer or detect an intentionally forged admission record in a different manifest.
Malformed admission metadata fails closed with an explicit corpus-unavailable result.

## Local validation

On the existing local PIB captures with pinned multilingual E5 and mDeBERTa, the NMMSS ₹12,000
claim returned two admitted passages. `pib-2323830-en-p1` had document ID `pib-2323830-en`,
coordinates `0:68`, capture hash
`bbe71bdf7f33fc654f5ee69951669db5b0244a810789df3ca0d57c5509dcde4a`, verified provenance and
eligible status; actual NLI returned entailment with raw score 0.9978574615. The historical
`pib-2295776-en-p1` had verified provenance but needed review as potentially outdated, and was
not sent to NLI. These are model outputs, not factual conclusions.

Automated coverage includes changed captures and source identity, missing/wrong hashes, invalid
offsets and window text, pending and outdated sources, Kannada and Hindi offsets, overlapping
window identity, NLI gating, API fields, and frontend display. Test-only source records and NLI
stubs do not constitute a real admission. No admission-review records or model checkpoints were
modified. Frontend npm audit reported zero vulnerabilities at the time checked.
Ruff formatting and lint and mypy passed; pytest passed 119 tests with the real fastText artifact
(one existing Starlette deprecation warning). Frontend tests passed 24, TypeScript checks and the
production build passed. The real PIB smoke used FastAPI TestClient with actual E5 and mDeBERTa;
the frontend provenance component was verified by automated rendering tests, not a browser run.
The follow-up review added malformed-manifest and forged-excerpt regression cases; its full suite
passed 120 tests, with the same existing warning.
