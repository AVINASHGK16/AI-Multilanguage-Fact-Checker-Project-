# RAG-7: multilingual retrieval evaluation foundation

## Starting point and audit

Started from RAG-6 `101e8d7cb4fa240ea6666c90f06e7b61af242d8d`; its full suite passed
(107 tests) with the local fastText model. E5 windows retain exact character slices, a window
SHA-256, and an index-parent ID; semantic search aggregates by maximum window cosine. The PIB
provider checks each retained HTML capture SHA-256 and verifies the excerpt is present before
indexing; M4 checks provenance, integrity and temporal eligibility before NLI. All five local
capture hashes matched. Two records were admitted and three remain pending; no admission changed.

**Offset and metadata limitation:** PIB `start_char`/`end_char` are offsets in the retained
*excerpt*, not byte offsets in the original HTML. For example, the two admitted excerpts occur
around decoded HTML character positions 43,688 and 50,883 in the local captures, while returned
whole-excerpt offsets start at zero. HTML character positions are not byte offsets and may vary
with newline decoding. The returned `parent_passage_id` is the manifest passage ID for a PIB
window; the generic index uses a generated parent ID. The capture SHA-256 and original document
ID are not exposed on each API window. Do not treat the window hash as the capture hash or the
window offset as an HTML byte coordinate. An independent mapping to the immutable capture is
needed for stronger auditability. Unicode grapheme clusters can also cross character boundaries.
M4 compares the returned excerpt with a reference slice supplied by the provider; it does not
independently re-hash the capture or reconstruct offsets. Integrity therefore depends on the
provider validating the parent capture and slice correctly before the handoff.

Vite was 6.4.6 and `npm audit --include=dev` reported zero findings at this check.
The existing seven-query RAG-5 diagnostic was rerun using real E5 without changing its labels:
all three methods recovered the expected item in the top three for 6/6 developer-labeled positive
queries; the unrelated `ocean penguin` query again returned zero BM25 candidates and six each for
E5 and hybrid. English E5 MRR was 0.75 for two positive examples. These are diagnostic outputs,
not independently reviewed accuracy estimates.

## Review packet

`docs/research/rag7-review-candidates.csv` contains six unreviewed pairs: three developer-authored
Kannada, Hindi and English claims crossed with two attributed, admitted PIB excerpts. The excerpts
were read from manifest records only after the local capture hashes and admission checks passed.
All human judgment, reviewer, date and adjudication fields are blank. The August deadline source
is historical; review its applicability, not simply its provenance. Both excerpts are English and
belong to one NMMSS source family, so these candidates cannot alone form independent development
and test splits or evaluate native-language source coverage. Pending Hindi/Kannada sources remain
excluded. The worksheet is a pilot, not a benchmark or independently reviewed data.
Each row contains both the manifest `passage_id` and the deterministic `indexed_passage_id` used
by the evaluator. To reproduce that mapping, set the evaluator `Document.document_id` to the
manifest passage ID and its `text` to the exact excerpt; do not substitute the release ID.

Generate a new worksheet without overwriting a reviewer's existing copy:

```powershell
$env:PYTHONPATH='src'
python scripts/prepare_rag7_review.py --manifest tests/fixtures/m3_e2_pib_candidates.json --capture-root 'C:\path\to\capture-root' --output reviewer-1.csv
```

Give separate copies to two qualified reviewers, who independently assess relevance
(`relevant`, `partially_relevant`, `irrelevant`), relation (`entails`, `contradicts`, `neutral`,
`unclear`), mismatch types and evidence sufficiency. Record reviewer identifiers, qualifications,
UTC review times, rationales, and any disagreement. A separate qualified person adjudicates
disagreements; exclude unresolved cases. The worksheet does not pre-fill decisions. RAG-6's
[protocol](../research/rag6-annotation-protocol.md) remains in force; retain both original
independent review sheets and confirm reviewer qualifications outside the repository.

## Frozen evaluator

After genuine review, a human data steward creates a frozen JSON corpus and labels. Every source
document has a document family and one `dev` or `test` split; translated and near-duplicate source
families must not be split. The evaluator builds each split's index separately and requires a
judgment for every passage in that split for every query, preventing unjudged passages from being
silently counted as irrelevant. Grades are 0 = irrelevant, 1 = partially relevant, 2 = relevant;
all grades above zero count for recall and MRR; nDCG uses graded gain `2^grade - 1`. NLI relation
and mismatches are separate human annotations and are not inferred by these metrics.

Corpus format: `corpus_id`, `documents` (the `Document` fields), `document_families` mapping
document IDs to source-family IDs, and `family_splits` mapping every family to `dev` or `test`.
Labels format: `queries` with `query_id`, `claim`, `language` (`kn`/`hi`/`en`), `split`,
`source_family`, `review_status` (`accepted` only), `reviewers` (two distinct objects containing
`id`, `qualification`, `reviewed_at_utc`), boolean `disagreement`, and if applicable distinct
`adjudicated_by` and `adjudicated_at_utc`. Each query has `judgments`, a mapping from generated
passage IDs to grades, and a boolean `no_relevant_evidence`. No-evidence queries require all grades
to be zero; positive queries require at least one nonzero grade.

A lock JSON includes `labels_sha256`, `corpus_sha256`, `human_review_confirmed: true`,
`confirmed_by` and `frozen_at_utc`. The person responsible must independently verify reviewer
identities, qualifications, actual decisions, dataset rights, near-duplicate isolation and the
freeze chronology. Hashes detect changes; self-declared JSON cannot prove those human facts. No
reviewed lock is supplied here. Do not tune ranking or abstention on the frozen test split.
The checker rejects review or adjudication timestamps after the freeze and rejects identical
source identifiers or exact source texts split across development and test. It cannot detect
near duplicates, translations, misdeclared families or fabricated review metadata.

```powershell
$env:PYTHONPATH='src'
python scripts/evaluate_rag7.py --labels reviewed-labels.json --corpus reviewed-corpus.json --manifest frozen-lock.json --model C:\path\to\verified-e5 --split test
```

The runner reports per-query ranked IDs, Recall@3/5, MRR@10, nDCG@10, latency and separate
no-relevant-evidence return behavior, plus per-language/method summaries and counts. Empty
positive denominators are null, not successes. There are currently **zero independently reviewed
RAG-7 queries**, so the runner was not used to claim research performance. Test-only artificial
review fixtures exercise code paths and are not a real review or evidence.

## Abstention research

No BM25 match is an observable lexical event, not proof of no evidence. E5/RRF can return
semantically similar but irrelevant material, including `ocean penguin` and wrong-city examples
in RAG-6. A genuine relevant passage can support, contradict or only partially address a claim.
Authentic but outdated evidence is a separate temporal/M4 state. Insufficient evidence requires
scope and relevance judgment, and is distinct from corpus-not-ready and model-unavailable.

The risk of missing relevance judgments is documented in [Upadhyay et al. (2024)](https://arxiv.org/abs/2405.04727);
the evaluator instead requires complete judgments for this small corpus. Selective-prediction
research studies abstention under distribution shift, but does not validate a threshold for this
project ([Choi et al. 2023](https://arxiv.org/abs/2306.04974)). Explore policies only on reviewed
development data, report false-return rate and coverage by language, then assess once on frozen
test families. Never call a rank or cosine a truth confidence. Source eligibility remains separate.

## Boundary experiment

`scripts/run_rag7_window_experiment.py` compares nonoverlapping and 16-token overlapping windows
on one deliberately constructed synthetic English paragraph, using the real pinned E5 tokenizer
and model with a reduced 64-token budget to create a boundary. The source text and hash are
synthetic; this is not PIB and does not change production windowing or any frozen labels. Actual
run: nonoverlap produced 3 windows and no single window contained the target phrase; overlap
produced 4 windows and did contain it. Maximum query cosine was 0.892904 and 0.894574
respectively. This single hand-constructed probe does not demonstrate improved retrieval accuracy.
Both policies retain source-relative character offsets, parent ID, source document and hash.
Overlap can increase duplicates, latency and accidental context; evaluate on reviewed families.
An explicitly test-only provider and stub NLI verified that M4 and NLI receive the same attributed
slice. It is not a real PIB admission or a real-model NLI evaluation of overlap.

No real reviewed accuracy, validated abstention policy or publication-readiness claim follows
from this work. The exact model and source corpus remain local and no checkpoints were modified.
Final validation: Ruff formatting and lint passed; mypy passed for 30 source files; pytest passed
113 tests including configured fastText integration (one existing Starlette deprecation warning);
frontend tests passed 22, TypeScript checks and the Vite build passed. The real E5 model was used
for the diagnostic and boundary probe; the overlap-to-NLI integration test used a test-only stub.
