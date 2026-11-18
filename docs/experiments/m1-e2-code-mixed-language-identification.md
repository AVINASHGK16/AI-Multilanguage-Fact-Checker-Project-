# M1-E2: Code-mixed language identification

**Status:** Completed isolated experiment; no production algorithm selected.
**Date:** 2026-11-18

## Question

What can deterministic Unicode script detection, sentence-level fastText identification, and a
small script-aware/token-level baseline tell us about Kannada, Hindi, English, romanized Indic,
and code-mixed input?

## Candidates and boundaries

| Candidate | Method | Result state | Added dependency / model |
| --- | --- | --- | --- |
| A | Unicode-range script spans (`Knda`, `Deva`, `Latn`) | Measured | None |
| B | fastText sentence-level language ID | Not evaluated | No `fasttext` package or approved model artifact present |
| C | Candidate A plus an explicit four-word romanized Indic token lexicon | Measured | None |

Candidate A calls a Latin span *Latin*, not English. Candidate C recognizes only `Naanu`,
`nodide`, `Maine`, and `padhi` as romanized Kannada/Hindi. It leaves `laptop`, `government`,
and `scheme` unresolved: such words are not enough to establish English in this experiment.

No model was downloaded. Candidate B returns `available=False`, retains its detected script spans,
and records that no sentence-level language prediction was made. Its timing below measures that
explicit missing-model result—not fastText inference.

## Fixture and method

[`tests/fixtures/language_identification_cases.json`](../../tests/fixtures/language_identification_cases.json)
has seven hand-authored reference cases: Kannada-English, Hindi-English, romanized Kannada,
romanized Hindi, ambiguous Latin-only text, and native-script Kannada/Hindi terms for laptop,
government, and scheme. Character spans are zero-based and end-exclusive. Punctuation and spaces
are not spans; Devanagari danda is reported as a Devanagari-script character span.

The labels are mechanically verified reference annotations, **not native-speaker human-reviewed
labels**. Therefore this record reports exact agreement with the fixture, but makes no
human-reviewed accuracy claim. A real accuracy decision requires independently reviewed data.

`scripts/run_language_identification_experiment.py` runs each candidate 200 times per case,
reports median in-process elapsed time, compares exact script/language spans, and uses
`tracemalloc` around one representative call for peak Python allocation. This is not process RSS,
model memory, or a hardware-independent benchmark.

## Actual local measurements

| Candidate | Median latency range (µs) | Peak Python allocation range (KiB) | Exact script spans | Exact language spans |
| --- | ---: | ---: | ---: | ---: |
| A | 15.40–34.25 | 1.96–3.45 | 7/7 | 4/7 |
| B (unavailable) | 10.40–19.90 | 1.08–1.74 | 7/7 | 0/7 |
| C | 19.00–41.15 | 1.90–3.79 | 7/7 | 7/7 |

The language-span result for C is an implementation-agreement check against a fixture whose
romanized entries deliberately mirror its tiny lexicon; it is not an estimate of real-world
accuracy. A's four matching language-span cases are native Kannada/Hindi plus the two cases where
every Latin token is intentionally unresolved. B cannot be scored for language because no model
was loaded.

Whole-sentence output is intentionally more conservative than a span list. A emits `kn` or `hi`
only when every detected span is one native script; mixed and Latin-only cases have no sentence
language. C emits `kn` for the romanized Kannada fixture and `hi` for the romanized Hindi fixture
because its recognized Indic tokens agree, but retains `uncertain=True` due to the unresolved
Latin tokens. B emits no whole-sentence prediction while its model is unavailable.

## Observations, uncertainty, and known errors

- `ನಾನು laptop scheme ಬಗ್ಗೆ ಸರ್ಕಾರದ ವರದಿ ನೋಡಿದೆ.` has Kannada and Latin spans. `laptop` and
  `scheme` remain unresolved rather than being labelled English.
- `मैंने laptop और government scheme पढ़ी।` similarly preserves the distinction between
  Devanagari/Hindi and Latin/script-only observations.
- `Naanu laptop scheme nodide.` and `Maine government scheme padhi.` are recognized only because
  their two romanized Indic tokens occur in C's explicit experiment lexicon. Other romanizations,
  spelling variants, names, and borrowed words are uncertain.
- `laptop government scheme` is all Latin script but has no language prediction. This is intended,
  not a failure to detect a script.
- Candidate A has no token language classifier. Candidate C incorrectly appears perfect on this
  tiny non-independent fixture and should be expected to fail beyond the four encoded words.
- Candidate B's actual inference latency, accuracy, package footprint, loaded-model memory, and
  behavior on romanized text are unknown until a specific approved fastText model is evaluated.

## Proposed decision

Keep A and C as transparent experimental baselines; keep B unavailable rather than downloading a
model implicitly. Do not select a production language-identification algorithm. Before any
selection, obtain a larger independently native-speaker-reviewed corpus, define code-mixed and
romanization policies, choose and approve a model artifact, then measure held-out accuracy,
calibration, latency, process RSS, package/model size, and deployment cost.
