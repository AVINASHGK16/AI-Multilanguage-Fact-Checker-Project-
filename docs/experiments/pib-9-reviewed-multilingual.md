# PIB-9 reviewed corpus pilot

The separate `tests/fixtures/pib9-reviewed-corpus-v1.json` preserves the original M3-E2 fixture. It contains two previously admitted English records and three pending multilingual records. Run `python scripts/pib9_review.py --manifest tests/fixtures/pib9-reviewed-corpus-v1.json --capture-root <local-capture-root> --review <review.json>` to record a review. Raw captures remain local.

Avinash GK, repository maintainer, approved historical-only use of all three multilingual passages and confirmed checking the listed source details and reuse, timezone and correction/withdrawal checks against a CSV report. He stated that the review was around 10:00 IST on 1 December 2026; that time is approximate. He subsequently said he was unsure whether the releases were still active or formally superseded. Therefore the decision is recorded as approval pending checks, with unknown withdrawal and supersession outcomes, not admission. A positive check that a status was examined does not establish its outcome.

| Passage | Decision | Applicability |
| --- | --- | --- |
| pib-2295776-en-p1 | Previously admitted | Historical deadline; held by temporal assessment |
| pib-2323830-en-p1 | Previously admitted | Existing reviewed record |
| pib-2071319-hi-p1 | Pending outcome confirmation | Historical only |
| pib-2275232-kn-p1 | Pending outcome confirmation | Historical only |
| pib-1861345-kn-p1 | Pending outcome confirmation | Historical only |

Local automated inspection verified all five retained capture hashes and exact excerpt inclusion. This establishes content integrity, not truth, authority, a current page match or a fresh withdrawal check. Raw captures cannot be reproduced by others without separately acquiring matching permitted files. A human must establish and record the actual withdrawal, correction and supersession findings for each pending release before admission. Historical-only evidence is marked potentially outdated and requires review before NLI. PIB source [reuse policy](https://www.pib.gov.in/content/102_2_Copyright-Policy.aspx?lang=1&reg=30) and third-party exclusions remain subject to the recorded human review.

Live verification of the Hindi PIB page could not be reproduced during this run because the web fetch returned a cache miss. Do not interpret these records as verified current guidance. Model results and browser verification must be reported separately when actually run.

## Actual model diagnostic

A local FastAPI `TestClient` run used the real local E5 encoder and mDeBERTa checkpoint, with this manifest and retained capture root. Each request returned HTTP 200 and only the two previously admitted English records; none of the pending multilingual sources appeared. The English NMMSS claim returned `entailment` (raw score 0.997857) for `pib-2323830-en-p1`. The Hindi PM Vidyalaxmi claim returned `entailment` (0.998290) for the same NMMSS passage, a misleading cross-topic result. The Kannada access-reform claim returned `neutral` (0.986518) for that passage. In all three runs, the superseded-deadline `pib-2295776-en-p1` was returned with a warning and did not reach NLI. Scores are uncalibrated model outputs, not factual confidence. Retrieval relevance has not been independently established; no claim-level verdict follows from these outputs.

A real browser run could not be completed: Vite and Uvicorn reported startup, but localhost requests from the browser and a separate shell timed out in this execution environment. No screenshots or browser success are claimed.

## Relevance safeguard and outstanding reviews

The coordinator now uses a narrow scheme-name guard after M4 eligibility and before NLI. Explicit NMMSS and PM Vidyalaxmi aliases are compared without comparing dates or amounts. A clearly different known scheme is excluded; unidentified or ambiguous topics are held as uncertain. A matching name is only a candidate for NLI, not a relevance validation or truth judgment. This is a limited hand-authored guard, not a general cross-language relevance model.

Before any of the following can be admitted, a reviewer must establish and record, separately for each source: the actual correction/withdrawal outcome; whether it has been formally superseded, with the source of that finding; and whether its historical-only restriction remains appropriate. Keep all three pending until these findings are confirmed:

- `pib-2071319-hi-p1`: withdrawal/correction outcome unknown; supersession outcome unknown.
- `pib-2275232-kn-p1`: withdrawal/correction outcome unknown; supersession outcome unknown.
- `pib-1861345-kn-p1`: withdrawal/correction outcome unknown; supersession outcome unknown.

The previously recorded 10:00 IST time is approximate; the role is repository maintainer, not independent reviewer. Hash checks do not grant approval. Historical-only sources, even if later admitted, remain held for temporal review before NLI.

Local browser recovery: services launched in a network-isolated execution context could not be reached from the browser. Starting the same services in the host context yielded HTTP 200 for `/api/health`, the Vite page, and `/api/health` through Vite's proxy. Browser testing showed the English NMMSS excerpt and the older-deadline warning. The Hindi cross-topic case is held for insufficient relevant evidence; no NLI result is created for the mismatched source.
