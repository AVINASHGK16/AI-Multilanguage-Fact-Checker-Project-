# AIML-24 Implementation Log

This is a chronological record of implemented work. It distinguishes working code from
placeholders and plans. If this log conflicts with repository files or test output, the discrepancy
must be flagged and corrected rather than treated as implementation evidence.

## F1-001 — Repository foundation

**Date:** 2026-11-18
**Objective:** Establish the approved Phase F1 foundation without NLP, retrieval, models,
databases, autonomous agents, or deployments.

### Files created

| Area | Files | What is actually present |
| --- | --- | --- |
| Packaging | [`pyproject.toml`](pyproject.toml), [`uv.lock`](uv.lock), [`.gitignore`](.gitignore), [`.env.example`](.env.example) | Python 3.12 configuration, reproducible lock, and local configuration template. |
| Contracts | [`src/aiml24/contracts/models.py`](src/aiml24/contracts/models.py) | Six versioned Pydantic models and controlled vocabularies. |
| Module boundaries | `src/aiml24/*/__init__.py` | Importable placeholders only; no algorithms or integrations. |
| Tests | [`tests/unit/test_contracts.py`](tests/unit/test_contracts.py), [`tests/fixtures/multilingual_inputs.json`](tests/fixtures/multilingual_inputs.json) | Six tests and five multilingual sample inputs. |
| Documentation | [`README.md`](README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md), [`docs/adr/`](docs/adr/), [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md), [`DECISION_LOG.md`](DECISION_LOG.md) | Setup, architecture, decisions, and project overview. |
| CI | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Formatting, lint, type, and test commands for Python 3.12. |

### Important code and how it works

The contract base class in [`models.py`](src/aiml24/contracts/models.py) adds a stable
`contract_version` and rejects unexpected fields. This makes accidental boundary changes visible.

1. `RawInput` does not strip whitespace. Its test supplies `"  ಬೆಂಗಳೂರು\\nMetro  "` and verifies
   the same string returns.
2. `NormalizedInput` requires both raw and derived text, preventing normalization from silently
   replacing user input.
3. `LanguageIdentificationResult` records a bounded confidence and code-mixing state; it does
   not identify a language itself.
4. `ExtractedClaim`, `RetrievedEvidence`, and `VerificationResult` connect through UUIDs. The
   test checks that a verification result contains the evidence identifier it used.
5. The fixture test checks category coverage, not linguistic correctness or model accuracy.

### Tests actually executed

| Command | Result |
| --- | --- |
| `uv lock --check` | Passed — lock resolution completed. |
| `uv run ruff format --check .` | Passed — 17 files formatted. |
| `uv run ruff check .` | Passed — all checks passed. |
| `uv run mypy` | Passed — no issues in 10 source files. |
| `uv run pytest` | Passed — 6 tests passed in 0.20 seconds. |

### Limitations and technical debt

- Module packages other than `contracts` are placeholders, not working features.
- Fixture labels do not establish multilingual accuracy; no native-speaker review has been
  performed or claimed.
- The contracts do not yet enforce claim-offset consistency or evidence-quality policy.
- The test run used local Python 3.12.16 managed by uv. Contributors need their own uv setup.

### Decisions applied and pending

Applied approved decisions: modular evidence-first boundaries, initial language scope, and Python
3.12/uv/pytest. Pending decisions include ratification of supporting tools, a Unicode
normalization policy, evidence sources, privacy/retention rules, retrieval strategy, model choice,
and deployment environment.

### Recommended next action

Seek explicit authorization for Input Understanding and Normalization. Define raw-text
preservation, Unicode transformation recording, and human-reviewed multilingual evaluation before
implementing NLP behavior.

## F1-002 — Documentation and decision transparency

**Date:** 2026-11-18
**Objective:** Make architecture, decisions, and completed work understandable without reading the
entire codebase.

### Files created or modified

| File | Change |
| --- | --- |
| [`PROJECT_GUIDE.md`](PROJECT_GUIDE.md) | Added plain-English architecture, module, stack, progress, and concept guide. |
| [`DECISION_LOG.md`](DECISION_LOG.md) | Added decision alternatives, rationale, status, consequences, and revisit conditions. |
| [`IMPLEMENTATION_LOG.md`](IMPLEMENTATION_LOG.md) | Added the F1-001 record and this documentation record. |
| [`README.md`](README.md) | Added navigation links to the documentation system. |
| [`docs/adr/0003-runtime-and-tooling.md`](docs/adr/0003-runtime-and-tooling.md) | Corrected status to distinguish authorized tools from provisional support-tool choices. |

### How it works

The guide is the entry point, the decision log records why and approval status, the ADRs retain
detailed technical decisions, and this log records actual work and test output. The documents link
to source rather than duplicating code. No application behavior or algorithm was added.

### Tests actually executed

The foundation quality gate was run while creating this documentation: lock check, Ruff format,
Ruff lint, mypy, and pytest all passed. The detailed command results remain recorded above. The
subsequent edits were Markdown-only and did not change executable code or dependency metadata.

### Limitations and pending approval

The decision log correctly marks Pydantic and the supporting tooling as Proposed because their
specific selection was not explicitly authorized. Model, retrieval, storage, privacy, deployment,
and normalization choices remain pending. The next action remains a separately authorized Input
Understanding and Normalization phase.

## M1-E1 — Normalization experiment

**Date:** 2026-11-18
**Objective:** Compare a conservative Unicode baseline with Indic NLP Library normalization without
selecting a production algorithm.

### Files created or modified

| File | Change |
| --- | --- |
| [`normalization.py`](src/aiml24/input_understanding/normalization.py) | Added isolated candidates A and B plus transformation/result records. |
| [`normalization_cases.json`](tests/fixtures/normalization_cases.json) | Added multilingual and Unicode-edge fixtures. |
| [`test_normalization.py`](tests/unit/test_normalization.py) | Added six experiment-specific checks. |
| [`run_normalization_experiment.py`](scripts/run_normalization_experiment.py) | Added a 200-run-per-case median-time runner. |
| [`pyproject.toml`](pyproject.toml), [`uv.lock`](uv.lock) | Added and locked `indic-nlp-library` 0.92. |
| [`docs/experiments/m1-e1-normalization.md`](docs/experiments/m1-e1-normalization.md) | Added method, actual output, limits, and proposed decision. |

### How it works

Candidate A uses Unicode NFC, then changes only CR/CRLF and non-breaking spaces. Candidate B runs
A, then sends only matching Devanagari or Kannada spans to Indic NLP Library. It records every
attempt, including no-op and unsupported cases. English and unknown/mixed declared input receive
the baseline and an explicit unsupported result for the Indic step.

### Actual results and limitations

The candidate-specific test suite passed: 6 passed in 0.30 seconds. The 200-run measurements and
side-by-side output are in the experiment record. No extra output change from B appeared in these
small fixtures, but that is not a semantic or multilingual-accuracy result. No production winner
was selected.

### Next recommended action

Request approval for a human-reviewed evaluation corpus and normalization policy before promoting
either candidate beyond experiment code.

## M1-E2 — Code-mixed language identification experiment

**Date:** 2026-11-18
**Objective:** Compare script-only, sentence-level fastText, and script-aware token/span approaches
without selecting a production language-identification algorithm.

### Files created or modified

| File | Change |
| --- | --- |
| [`language_identification.py`](src/aiml24/input_understanding/language_identification.py) | Added isolated candidates A–C, script and language spans, and explicit uncertainty. |
| [`language_identification_cases.json`](tests/fixtures/language_identification_cases.json) | Added seven Kannada/Hindi/English/romanized/code-mixed reference cases. |
| [`test_language_identification.py`](tests/unit/test_language_identification.py) | Added four checks for span offsets, ambiguity, missing model behavior, and required terms. |
| [`run_language_identification_experiment.py`](scripts/run_language_identification_experiment.py) | Added 200-run median timing, exact-span comparison, and `tracemalloc` allocation reporting. |
| [`m1-e2-code-mixed-language-identification.md`](docs/experiments/m1-e2-code-mixed-language-identification.md) | Added method, results, limitations, and decision recommendation. |

### Actual results and limitations

Candidate A detected all checked-in script spans, but deliberately refused to call Latin text
English. Candidate C matched the small fixture's language spans by using an explicit four-word
romanized Indic lexicon and leaving `laptop`, `government`, and `scheme` unresolved. Candidate B
returned an explicit unavailable result because no fastText package/model was added or downloaded.
The fixture is not native-speaker-reviewed, so these are mechanical agreement results—not
human-reviewed accuracy. No production winner was selected.

### Tests actually executed

`pytest tests/unit/test_language_identification.py` passed: 4 passed in 0.28 seconds. The runner
completed all 21 candidate/case rows; detailed measured ranges are in the experiment record.
Full-project checks could not run in this sandbox because the repository's uv virtual-environment
trampoline cannot spawn its Python child; the global interpreter also lacks the prior
`indic-nlp-library` and Ruff dependencies. This is an environment limitation, not a passing claim.

### Next recommended action

Obtain independently native-speaker-reviewed labels and explicit approval of a specific model
artifact before testing model-based language identification.

## P1-001 — Private repository publication

**Date:** 2026-11-18
**Objective:** Publish the AIML-24 foundation and M1 experiment record without changing project
algorithms or rewriting Git history.

### Publication record

The reviewed project was committed to `main` as
`8d025bb2722a33261aadc2d5f9dfb028cacf97b3` with the message
`chore: initialize AIML-24 foundation and M1 experiments`, then pushed without force to the empty,
private repository `https://github.com/AVINASHGK16/AI-Multilanguage-Fact-Checker-Project-.git`.
The commit contains 36 files: source/contracts, both M1 experiments, fixtures/tests, scripts,
documentation/ADRs, CI workflow, dependency manifest, and lockfile.

### Security and validation

`.gitignore` excludes `.env`, environments, caches, tool directories, build artifacts, and common
editor files. The staged-file list contained no ignored local/runtime material, and content scans
found no credentials, private keys, or API-key-shaped values. There was no prior commit history to
rewrite or audit. The earlier M1-E2 environment limitation remains documented above as a historical
result; for this publication, `uv lock --check`, Ruff format/lint, mypy, and pytest were rerun
successfully (16 tests passed; pytest emitted only a cache-directory permission warning).

## M1-E3 — fastText language identification

**Date:** 2026-11-18
**Objective:** Implement the owner-selected initial fastText sentence-level model beside Unicode
script detection without making a production-quality claim.

### Delivered work and results

Added a lazy, cached model adapter; checksum-verifying model setup; deterministic mock tests;
opt-in actual-model integration tests; and a 200-run evaluation script. The official 938,013-byte
`lid.176.ftz` artifact achieved 8/10 dominant-label matches on handcrafted cases. Both romanized
Indic cases were predicted as English and marked uncertain. The full result, checksum, license,
Windows compatibility, and deployment limitations are in the M1-E3 experiment record.

After pinning `numpy<2` for `fasttext-wheel` compatibility, Ruff format/lint and mypy passed.
Standard pytest passed: 20 passed, 3 optional integration tests skipped without a model path. With
the locally verified model path set, all three native-script integration tests passed. Pytest
emitted only the existing cache-directory permission warning.

### Corrective review update

Removed the duplicate `fasttext-wheel` declaration and regenerated the lockfile. Script diversity
now produces `suspected` code mixing, not a confirmed `is_code_mixed=True` result; Latin-only
romanized Kannada-English remains `unknown`. Multi-line raw input is preserved and uses a recorded,
inference-only line-break-to-space representation for fastText. The uncalibrated uncertainty
threshold remains constructor-configurable. New regressions cover these behaviors, and the record
now separates normal CI from opt-in actual-model tests and setup checksum verification from runtime
load validation. The correction suite passed: 23 standard tests, 3 skipped model integrations,
and 3 passed opt-in actual-model integrations.

## UI-1 — Multilingual experiment workbench

**Date:** 2026-11-18
**Objective:** Add a local React/FastAPI interface for existing M1 experiments without adding new
NLP algorithms or claiming fact-checking capability.

### Delivered work

Added strict FastAPI health, normalization, and language routes with a 10,000-character input
limit, local-origin CORS, cached fastText reuse, and explicit missing-model errors. Added a strict
TypeScript React/Vite interface that renders actual backend responses, including raw/processed text,
scripts, candidates, uncertainty, latency, transformations, errors, and copyable JSON.

### Targeted corrections

Candidate B now selects `kn` or `hi` explicitly. The frontend has race-safe request handling,
non-JSON error handling, and regression coverage. CI now runs Node 22, `npm ci`, TypeScript checks,
frontend tests, and the Vite build while retaining Python checks. The audit investigation and final
state are recorded in the UI-1 workbench record.

The final audit is not clean: `vite@6.2.7` remains one direct high-severity development-tooling
finding. The project deliberately avoids the alternative 6.4.6 version because this environment's
audit reintroduces four high transitive findings. The full advisory paths, scope, and rationale are
in `docs/experiments/ui-1-workbench.md`.

`npm ci`, TypeScript checking, Node/tsx frontend regression tests, and the Vite build passed after
stale local dev-server children were stopped. Full `npm audit` still reports the documented one
Vite dev-tool finding; `npm audit --omit=dev` passed with zero findings and is the CI supply-chain
gate for shipped dependencies.

## UI-1 post-merge manual API check

**Date:** 2026-11-18

Using the locally provisioned fastText artifact through the FastAPI endpoint, manual checks returned
`kn` for Kannada, `hi` for Hindi, and `en` for English. A multiline Kannada/Latin statement returned
`kn`, preserved the raw input, and reported `line_breaks_to_spaces` as its inference-only form.
A Kannada/Latin mixed statement returned `kn` with `code_mixing_status="suspected"`; neither case
claimed confirmed code mixing. No unexpected language label or raw-text mutation was observed.

## M1-V1 — Existing NLP pipeline readiness evaluation

**Date:** 2026-11-18

Added a 100-case, developer-authored and explicitly provisional readiness corpus plus a runner
that invokes the already implemented normalizers, script detector, and actual locally provisioned
fastText model without changing their behavior. The warm local run measured 80/100 provisional
dominant-label agreement, 55.95 microseconds p50 and 86.10 microseconds p95 inference latency,
and 100/100 raw-input preservation. Native script and mixed-script groups were 45/45 provisionally
correct, while romanized Kannada/Hindi was 0/12 and is excluded from the recommended demo scope.

The evaluation found three false-high-confidence wrong results at the existing uncalibrated 0.60
threshold, including a romanized Kannada sentence classified as Italian at 0.9832. This work makes
no production-readiness claim and does not change expected labels or algorithms. The full evidence,
acceptance assessment, and scope recommendation are in
`docs/experiments/m1-v1-readiness.md`.

### PR #3 final evaluation corrections

Reconciled the report's confusion matrix with the 100-case fixture and runner: provisional
expected-language totals are Kannada 37, Hindi 37, and English 26. The report now records that
Candidate B was evaluated using fixture-declared language rather than automatic routing. It also
requires a V1 warning that predictions are unvalidated and Romanized Indic is unsupported, while
explicitly noting that this warning cannot perfectly detect Romanization. The high-confidence
Italian result for `rm02` demonstrates that the uncalibrated 0.60 threshold cannot reliably
address Romanized failures.

## M2-A — Tokenization experiment

Added two deterministic, dependency-free tokenizer candidates and the `/api/experiments/tokenize`
workbench route. Candidate A is whitespace-only; Candidate B emits structured word, date, number,
currency, and punctuation tokens while retaining Kannada and Devanagari blocks. The API reports
raw and Candidate-A-normalized token offsets separately, never claiming a cross-text mapping.
Candidate B is selected only as the experimental workbench default. Tests cover multilingual,
mixed-script, negation, date, amount, currency, punctuation, and raw/normalized offset cases.

### M2-A API and browser smoke test

The current-branch FastAPI server returned Candidate A tokens `No,` and `scheme!` with attached
punctuation. Candidate B returned a decomposed `Café` raw token at `[0, 5)`, `₹1,250` at `[6, 12)`,
and the NFC normalized `Café` token at `[0, 4)`, proving the separately reported coordinate
systems. In the real React workbench, Candidate A displayed attached punctuation while Candidate B
displayed standalone `.`, `;`, and `।` tokens plus intact currency/date tokens. An initial 404 was
traced to a stale local backend on port 8000; restarting the test servers on the current branch
resolved it without a product-code change.

## M2-B — Claim checkability experiment

Added a strict contract and two dependency-free experiments that classify apparent checkability,
not truth. The 14-case developer-authored provisional corpus covers English, Kannada, Hindi, and
mixed-script examples of assertions, questions, opinions, requests, and uncertainty. Candidate A
is deliberately abstaining (1/14); cue-based Candidate B matches 14/14 by design on this small
cue-overlapping fixture. The result is documented as behavior verification, never model accuracy
or a production-selection claim.

### M2-B final local adversarial validation

Added a separate 24-case developer-authored provisional adversarial set without changing Candidate
A/B rules, labels, keywords, or thresholds. Candidate A abstained to `uncertain` and matched 5/24;
Candidate B matched 13/24. Candidate B's three opinion-wrapped and three request-embedded factual
assertions were false negatives, while three hedged futures and two ambiguous short fragments were
false positives. The full confusion matrix, per-category breakdown, original 14-case in-sample
result, and no-go recommendation for automated V1 classification are recorded in the M2-B report.

## M2-C — Explicit claim intake design

Documented a design-only explicit user-submitted claim flow. It validates structural input limits
and preserves raw text for later evidence work, without using M2-B Candidate B to approve or
reject a submission. No endpoint, UI, model, retrieval, or verification behavior was added.

## M2-C1 — Explicit claim intake API

Added `POST /api/v1/claims` to accept structurally valid explicit multilingual statements up to
5,000 Unicode characters. It preserves the text exactly and returns a UUID, UTC timestamp,
`accepted_for_later_processing`, and `persistence="not_persisted"`. No database or other storage
exists: duplicate requests receive separate acknowledgements and all acknowledgements are lost on
restart. M2-B is not imported or invoked, so subjective and uncertain explicit submissions are
accepted without a checkability gate.

### Workbench smoke test

Using the React workbench at its configured `http://localhost:5173` origin and the real local
backend/model, a Kannada/Latin statement returned `kn` with Kannada and Latin spans and
`code_mixing_status="suspected"`. A two-line Kannada/English statement preserved the newline in
the API JSON, recorded `line_breaks_to_spaces` only for fastText inference, returned `kn`, and
showed uncertainty. A romanized Kannada statement, `Idu sari alla anta helidaru.`, returned Italian
(`it`) at 0.9832 without uncertainty; this expected limitation is recorded as a failure, not a
successful result. The UI showed backend data rather than mock output. Access from `127.0.0.1:5173`
was rejected by the deliberately localhost-only CORS policy; that is configuration enforcement,
not a changed application defect.

## M3-E1 — Local evidence retrieval evaluation

Added two deterministic local lexical retrieval candidates and a ten-passage developer-authored
synthetic corpus. `POST /api/experiments/retrieve` and the workbench now expose the exact original
query, method, ranks, raw scores, excerpts and unverified synthetic source metadata without
producing citations, verification outcomes, or truth claims. The frozen 16-query provisional
evaluation produced A/B R@1 of 13/14 and 12/14, respectively, with both candidates failing the
deliberate cross-language case and correctly returning no result for 2/2 unrelated queries. This
is a controlled demonstration experiment only; the complete methodology, latency figures, and
failure analysis are in `docs/experiments/m3-e1-evidence-retrieval.md`.

## M4-E1 — Evidence evaluation architecture

Added a deterministic, non-verdict readiness layer for retrieved passages. It separately checks
source provenance status, exact excerpt integrity, publication-date quality, and the limited
meaning of a lexical score, returning only eligible, needs-review, or excluded processing status.
Synthetic and withdrawn sources are excluded; pending admission, missing/ambiguous dates, and
missing excerpt references require review. A typed NLI adapter Protocol and explicit unavailable
adapter establish the future model boundary without installing a model or producing predictions.
The M3-E2 connection remains blocked until an independently reviewed admitted source is available.
# RAG-6 — research readiness (2026-11-26)

From main `12f9ad0`, added exact offset-preserving E5 windows for the admitted PIB hybrid
provider, a blank independent-review worksheet and structural checks, corrected the current
architecture/workbench documentation, and updated Vite 6.2.7 to 6.4.6 after a full npm audit.
Existing benchmark labels, local checkpoints and source-admission records were not changed.
The unchanged seven-case synthetic diagnostic and a real multilingual E5 window smoke test ran;
findings and the lack of reviewed relevance/abstention labels are in
[`docs/experiments/rag-6-readiness.md`](docs/experiments/rag-6-readiness.md). This does not
establish factual accuracy or a production-ready abstention threshold.

## RAG-7 — review foundation (2026-11-26)

Prepared six unreviewed multilingual claim/passage pairs from two admitted, capture-verified PIB
excerpts; added a frozen-label evaluation runner and a synthetic overlapping-window experiment.
No human review or new admission was fabricated, no benchmark was modified and overlap is not
enabled in the production pipeline. See [RAG-7 research record](docs/experiments/rag-7-multilingual-evaluation.md).

## RAG-8 — evidence provenance (2026-11-26)

Added manifest-backed capture, retained-excerpt and window validation before real-source NLI;
exposed provenance fields in the API and workbench. The [RAG-8 record](docs/experiments/rag-8-evidence-provenance.md)
documents actual model smoke results and limitations. Local source admission and model artifacts
were not changed.
