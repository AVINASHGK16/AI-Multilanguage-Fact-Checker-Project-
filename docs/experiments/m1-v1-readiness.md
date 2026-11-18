# M1-V1: Existing NLP pipeline readiness

**Status:** Evaluation complete. Conditional go for a deliberately narrow local demonstration; no-go for romanized Indic input or a general language-identification claim.

## Scope and methodology

This validation ran the existing Unicode NFC normalizer, optional Indic NLP normalizer, Unicode script detector, and official compact fastText `lid.176.ftz` adapter unchanged. It adds no model, dictionary, transliteration, label revision, or algorithm behavior.

The corpus is [`m1_v1_readiness_cases.json`](../../tests/fixtures/m1_v1_readiness_cases.json): 100 deliberately varied developer-authored cases. It covers native Kannada, Hindi, and English; mixed-script text; romanized Indic; short text; colloquial and misspelled text; names, schemes, negation, quantities, dates; Unicode/whitespace/punctuation edges; and multiline input. Every label is **provisional**, not independently native-speaker-reviewed ground truth. Agreement below is not an accuracy claim.

```powershell
.\.venv\Scripts\python.exe scripts\run_m1_v1_readiness.py --summary-only
```

Omit `--summary-only` for all per-case records, or pass `--case rm02` (repeatable) for selected records. The runner retains raw text, calls existing adapters, and has no code path that changes a fixture label or model output.

## Implemented capabilities and boundaries

| Capability | Current behavior | Boundary |
| --- | --- | --- |
| Candidate A normalization | NFC, CR/CRLF-to-LF, NBSP-to-space, with transformations | Raw text remains exact and separate. |
| Candidate B normalization | Candidate A plus Indic NLP for caller-declared `kn`/`hi` | Experimental; unsupported for other declared languages. |
| Script detection | Unicode spans such as `Knda`, `Deva`, and `Latn` | A script is not a language label. |
| fastText | One sentence-level dominant label and ranked scores | Not token/word language identification; scores are uncalibrated. |
| Code mixing | Multiple scripts means `suspected`, not confirmed | Latin-only romanization remains `unknown`. |

## Measured results

Environment: Windows local run, Python 3.12 virtual environment, official 938,013-byte `lid.176.ftz`. First cached-model load plus warm-up inference took 406.56 ms. Warm inference was p50 **55.95 microseconds** and p95 **86.10 microseconds** over 100 inputs. Process RSS was not measured; artifact size is the only footprint evidence.

| Category | Provisional agreement | Samples |
| --- | ---: | ---: |
| Native Kannada | 11/11 (100%) | 11 |
| Native Hindi | 11/11 (100%) | 11 |
| Native English | 11/11 (100%) | 11 |
| Kannada-English mixed script | 6/6 (100%) | 6 |
| Hindi-English mixed script | 6/6 (100%) | 6 |
| Romanized Kannada | 0/6 (0%) | 6 |
| Romanized Hindi | 0/6 (0%) | 6 |
| Short inputs | 7/11 (63.6%) | 11 |
| Colloquial inputs | 3/7 (42.9%) | 7 |
| Misspellings | 3/3 (100%) | 3 |
| Names/entities | 7/7 (100%) | 7 |
| Negation | 3/3 (100%) | 3 |
| Unicode/whitespace/multiline/punctuation | 12/12 (100%) | 12 |
| **All cases** | **80/100 (80.0%)** | **100** |

Confusion counts (provisional expected -> actual): `kn` (37) -> `kn` 28, `en` 4, `it` 3, `et` 1, `zh` 1; `hi` (37) -> `hi` 28, `en` 3, `it` 2, `la` 1, `eo` 1, `eu` 1, `fi` 1; `en` (26) -> `en` 24, `de` 1, `sw` 1. These row totals are 37 + 37 + 26 = 100 and reconcile exactly with the fixture and runner output.

Forty-three results carried uncertainty. Three incorrect results still had a top score at or above the uncalibrated 0.60 threshold (`rm02`, `sh04`, `co10`), so scores must not be presented as calibrated confidence.

## Representative failures and successes

| Case | Existing output | Finding |
| --- | --- | --- |
| Native Kannada `kn01` | `kn`, 0.9985 | Correct provisional label and Kannada spans. |
| Native Hindi `hi01` | `hi`, 0.9450 | Correct provisional label and Devanagari spans. |
| Native English `en01` | `en`, 0.9739 | Correct provisional label and Latin spans. |
| Mixed Kannada `mx01` | `kn`, mixing `suspected` | `Metro` is a Latin span; this does not confirm language mixing. |
| Romanized Kannada `rm02` | `it`, 0.9832, not uncertain | False-high-confidence failure for `Idu sari alla anta helidaru.` |
| Short English `sh04` | `de`, 0.6450 | `scheme` is too short/ambiguous for a reliable sentence label. |
| Unicode `un01` | `Café reported\n42 cases.` | Recorded NFC, NBSP, and line-ending transformations. |

## Normalization and failure handling

All 100 `RawInput.text` values matched both normalization results' `raw_text`: **100/100 raw preservation**. Candidate A visibly changed only `un01`; it was the expected recorded Unicode/line-ending case. No independent semantic review occurred, so this is observed transformation safety, not a general meaning-preservation guarantee. Candidate B was supported for 74/100 inputs because it only applies to declared Kannada/Hindi cases. For this evaluation, that declaration came from each fixture's provisional `expected` label; Candidate B was **not** routed by fastText or by automatically detected language. This is an evaluation control, not an implemented language-routing pipeline.

The FastAPI endpoint reports a missing or unloadable model as HTTP 503 with `model_unavailable`; existing API tests cover it without any runtime download.

## Acceptance assessment

| Proposed criterion | Status | Evidence |
| --- | --- | --- |
| Native Kannada/Hindi/English at least 95% | **Met provisionally** | 33/33, with developer-authored labels. |
| Mixed-script dominant label at least 85% | **Met provisionally** | 12/12; not token-language accuracy. |
| Romanized Indic at least 75% if V1 includes it | **Missed** | 0/12; exclude it. |
| Raw input preserved exactly | **Met** | 100/100. |
| Meaning-critical normalization preserved | **Partially verified** | Expected edge only; no native-speaker semantic review. |
| Missing-model/API failure graceful | **Met by existing API tests** | Explicit 503 and no download. |
| Interactive local latency | **Met locally** | 55.95 us p50 / 86.10 us p95 warm; first load 406.56 ms. |

## Recommendation

**Conditional go** for a local presentation restricted to native Kannada, Devanagari Hindi, ordinary English, and visibly mixed-script inputs. Show actual sentence-level output, score ranking, script spans, uncertainty, and `suspected` rather than confirmed mixing. Do not call this fact-checking.

V1 must visibly warn that language predictions are unvalidated experimental outputs and that Romanized Kannada/Hindi is unsupported. This warning is a scope boundary, not a perfect Romanization detector: the current system cannot reliably determine that every Latin-script sentence is Romanized Indic. The `rm02` Italian result (0.9832) proves that the uncalibrated 0.60 threshold cannot reliably solve this problem: it is wrong, above the threshold, and not marked uncertain.

Exclude romanized Kannada/Hindi and claims about one-word, token-level, or general language detection. Before broader V1 use, obtain independently native-speaker-reviewed held-out data, evaluate calibration and false-high-confidence behavior, define abstention policy, and measure RSS/container memory. Those are evaluation needs, not changes made here.

## Validation evidence

The runner used the real local artifact and unchanged adapters. Quality-gate results and React/FastAPI smoke-test evidence are recorded in the implementation log for this change.
