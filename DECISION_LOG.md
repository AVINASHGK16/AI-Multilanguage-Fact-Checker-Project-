# AIML-24 Decision Log

This log explains significant technical choices. An **Approved** status means the project owner
explicitly authorized the choice. A repository implementation does not, by itself, make a choice
approved.

| ID | Decision | Status | Reference |
| --- | --- | --- | --- |
| DL-001 | Modular evidence-first boundaries | Approved | [ADR 0001](docs/adr/0001-modular-evidence-first-boundaries.md) |
| DL-002 | Initial language scope | Approved | [ADR 0002](docs/adr/0002-initial-language-scope.md) |
| DL-003 | Python 3.12, uv, and pytest | Approved | [ADR 0003](docs/adr/0003-runtime-and-tooling.md) |
| DL-004 | Pydantic contracts | Proposed | [`models.py`](src/aiml24/contracts/models.py) |
| DL-005 | Ruff, mypy, and Hatchling | Proposed | [`pyproject.toml`](pyproject.toml) |
| DL-006 | Models, retrieval, storage, and agents | Proposed: defer selection | [ADR 0004](docs/adr/0004-deferred-technology-selection.md) |
| DL-007 | Normalization candidate comparison | Experimental | [M1-E1 record](docs/experiments/m1-e1-normalization.md) |
| DL-008 | Code-mixed language-identification comparison | Experimental | [M1-E2 record](docs/experiments/m1-e2-code-mixed-language-identification.md) |
| DL-009 | fastText initial sentence-level language-ID model | Owner-selected; production pending | [M1-E3 record](docs/experiments/m1-e3-fasttext-language-identification.md) |
| DL-010 | UI-1 local experiment workbench | Experimental | React/FastAPI local boundary |

## DL-001 — Modular evidence-first boundaries

**Problem:** A combined application makes language and retrieval experiments difficult to replace
or test independently.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| One combined application | Quick initial prototype | Tightly coupled parts |
| Independent modules with contracts | Clear responsibilities; experiment-friendly | Contract maintenance |

**Recommended approach:** Independent modules joined by versioned contracts. **Status:** Approved.
The project owner approved this architecture.

**Consequences and revisit conditions:** More interface tests are needed as modules arrive. Revisit
only if measured integration overhead blocks small experiments. See [ADR 0001](docs/adr/0001-modular-evidence-first-boundaries.md).

## DL-002 — Initial language scope

**Problem:** Broad language support without evaluation would create unsupported quality claims.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Kannada, Hindi, English first | Focused fixtures and evaluation plan | Does not yet serve Tamil or Telugu |
| All five languages immediately | Wider stated coverage | Higher evaluation risk |

**Recommended approach:** Kannada, Hindi, and English first; Tamil and Telugu are future work.
**Status:** Approved.

**Consequences and revisit conditions:** Language support is not an accuracy claim. Add a language
only after human-reviewed evaluation criteria exist. See [ADR 0002](docs/adr/0002-initial-language-scope.md).

## DL-003 — Python 3.12, uv, and pytest

**Problem:** Contributors need a reproducible runtime and a way to verify behavior.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Python 3.12 + uv + pytest | Explicit runtime, lockfile, familiar tests | Contributors need tools installed |
| Unpinned runtime and ad-hoc installs | Lower initial setup | Reproducibility risk |

**Recommended approach:** Python 3.12 with uv and pytest. **Status:** Approved.

**Consequences and revisit conditions:** `uv.lock` must be updated intentionally with dependency
changes. See [ADR 0003](docs/adr/0003-runtime-and-tooling.md).

## DL-004 — Pydantic contracts

**Problem:** Module handoffs need field validation and serializable schemas.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Pydantic | Runtime validation and clear Python models | Dependency and validation semantics |
| Dataclasses/manual validation | Fewer dependencies | More custom validation code |

**Recommended approach:** Retain Pydantic for the foundation because contracts are small and
testable. **Status:** Proposed; it is implemented but not owner-approved.

**Consequences and revisit conditions:** Revisit before public API stabilization if performance,
schema-generation, or dependency constraints conflict with requirements.

## DL-005 — Ruff, mypy, and Hatchling

**Problem:** The project needs formatting, static type checks, and a build backend for CI.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Ruff + mypy + Hatchling | Fast checks; strict type baseline; standard packaging | Additional tool choices |
| Other tools | May fit another ecosystem | Would require replacing CI |

**Recommended approach:** Keep these tools for F1 validation. **Status:** Proposed; the project
owner authorized formatting/type checking, but not these particular tools.

**Consequences and revisit conditions:** Revisit when organization-wide tooling standards exist.

## DL-006 — Defer AI, retrieval, storage, and agent framework

**Problem:** Selecting technology before experiments risks unjustified complexity.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Defer selection | Lets evidence guide cost, quality, and operations | Some later work is blocked |
| Select now | Faster prototype start | Premature commitment |

**Recommended approach:** Defer selection until reproducible experiments and source, privacy,
cost, and deployment criteria are approved. **Status:** Proposed: defer selection.

**Consequences and revisit conditions:** No model, vector database, search service, database, or
agent framework may be introduced under this decision. See [ADR 0004](docs/adr/0004-deferred-technology-selection.md).

## DL-007 — Normalization candidate comparison

**Problem:** Selecting Indic-specific behavior without tests could alter meaning.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Unicode NFC baseline | Small, transparent, applies to every input | No Indic-specific canonicalization |
| Indic NLP after baseline | May handle Indic script variants | Extra dependency and language-specific risk |

**Recommended approach:** Keep both candidates isolated; do not choose a production winner.
**Status:** Experimental. The project owner authorized the comparison, not a final selection.

**Consequences and revisit conditions:** Candidate B reports English and unknown/mixed declared
input as unsupported. Revisit only after native-speaker review, a transformation policy, and
deployment-cost analysis. See the [M1-E1 record](docs/experiments/m1-e1-normalization.md).

## DL-008 — Code-mixed language-identification comparison

**Problem:** Treating Latin script as English would misclassify romanized Indic and borrowed words;
choosing a model before an evaluation corpus would make its quality unknowable.

| Alternative | Advantages | Disadvantages |
| --- | --- | --- |
| Unicode script spans | Transparent and dependency-free | Does not identify Latin-script language |
| fastText sentence model | Broad sentence-level language predictions | Requires an approved model and cannot expose code-mixed spans alone |
| Script-aware token baseline | Explicit ambiguity and romanized-token handling | Tiny lexicon is not generalizable |

**Recommended approach:** Retain all three as an experiment. Do not download a model implicitly
and do not select a production winner. **Status:** Experimental.

**Consequences and revisit conditions:** The fastText candidate is explicitly unavailable, not a
negative quality result. Revisit after native-speaker-reviewed held-out labels, a code-mixing
policy, an approved model artifact, and latency/memory/deployment measurements. See the
[M1-E2 record](docs/experiments/m1-e2-code-mixed-language-identification.md).

## DL-009 — fastText initial sentence-level language-ID model

**Problem:** The project needs a reproducible initial local model for sentence-level language
identification without an LLM or external inference API.

**Decision:** The owner selected fastText `lid.176.ftz` for further evaluation. It remains
sentence-level, retains independent Unicode script spans, and does not label individual words.
**Status:** Owner-selected; production pending.

**Consequences and revisit conditions:** Model binaries remain outside Git and CI. The
Windows-compatible `fasttext-wheel` binding requires `numpy<2`; production requires independently
reviewed accuracy, calibration, code-mixing and romanization evaluation, process-memory,
container-footprint, license, and abstention-policy review.

## DL-010 — M2-A tokenization experiment

**Problem:** The workbench needs inspectable boundaries without treating whitespace splitting as a
language-aware solution.

**Decision:** Keep whitespace Candidate A and structured Unicode-aware Candidate B as deterministic
experiments. Candidate B is the workbench default only because it separates punctuation and keeps
dates/currency/numbers intact. **Status:** Experimental; not production-selected.

**Consequences and revisit conditions:** Raw and normalized offsets remain distinct coordinate
systems. Revisit after native-speaker review, code-mixed/abbreviation/entity coverage, and a
downstream offset-mapping policy.

## DL-011 — M2-B claim checkability experiment

**Problem:** A fact-checking system must distinguish potentially checkable content from truth.

**Decision:** Compare a syntax-only abstention baseline with a small, explicit cue baseline.
Classifications describe checkability only and exclude verification, evidence, and truth scores.
**Status:** Experimental; no production classifier is selected.

**Consequences and revisit conditions:** Cue lists are not general multilingual understanding. Revisit
only with native-speaker-reviewed held-out labels, annotation guidance, code-mixed/romanized/error
analysis, and an explicit multi-claim and abstention policy.

## DL-012 — M2-C explicit user-submitted claim intake

**Problem:** User intent to submit text for later review is separate from an experimental
classifier's checkability assessment.

**Decision:** Design M2-C so structural validation and explicit user submission control intake.
M2-B output may be optional explanatory metadata but must not automatically approve or reject a
submission. **Status:** Design only; no endpoint or workflow is selected.

**Consequences and revisit conditions:** Before implementation, resolve privacy/retention, multi-
claim handling, user explanations, and the link to later evidence-oriented stages.

## DL-013 — M3-E1 local lexical retrieval remains experimental

**Problem:** Later verification needs traceable candidate evidence, but selecting a source system
or semantic retrieval model before provenance and relevance evaluation would overstate capability.

**Decision:** Compare deterministic token overlap and BM25 only on a checked-in, explicitly
synthetic corpus. Keep raw scores and excerpts traceable, filter zero-overlap results, and expose
the experiment in the local workbench with an unverified-source warning. **Status:**
Experimental; no production retrieval algorithm is selected.

**Consequences and revisit conditions:** The experiment cannot retrieve real evidence, bridge
languages, understand negation, or establish truth. Revisit only after a licensed, verified source
corpus, source metadata/freshness policy, independently reviewed multilingual relevance labels,
and a separate approval for any embedding or external retrieval capability.
