# M1-E1: Conservative Unicode vs Indic NLP normalization

**Status:** Completed experiment; no production algorithm selected.
**Date:** 2026-11-18

## Question

Does Indic NLP Library normalization produce a useful, safe improvement over a small Unicode NFC
baseline for Kannada, Hindi, and English?

## Candidates

| Candidate | Algorithm | Scope |
| --- | --- | --- |
| A | Unicode NFC, then CR/CRLF-to-LF and non-breaking-space-to-space conversion | All declared languages |
| B | Candidate A, then Indic NLP Library only on matching Hindi/Devanagari or Kannada script spans | Declared `hi` or `kn` only |

Candidate B never runs Indic normalization for declared English or unknown/mixed input. For Hindi
and Kannada input, it normalizes only matching Unicode script spans and preserves Latin text,
numbers, punctuation, and other scripts.

## Inputs and checks

Fixtures in [`tests/fixtures/normalization_cases.json`](../../tests/fixtures/normalization_cases.json)
cover Kannada, Hindi, English, mixed scripts, numbers, named entities, negation, punctuation,
and one Unicode edge case. [`tests/unit/test_normalization.py`](../../tests/unit/test_normalization.py)
checks raw-input preservation, transformation records, no whitespace collapsing, English rejection
by Candidate B, and Latin-span preservation in Kannada input.

No spelling correction, translation, fact inference, language identification, or retrieval occurs.

## Actual measurement

[`scripts/run_normalization_experiment.py`](../../scripts/run_normalization_experiment.py) called
each candidate 200 times per fixture and reported median per-call elapsed time locally. These are
experiment observations, not hardware-independent benchmarks.

| Fixture | A median µs | B median µs | B supported? | Output change |
| --- | ---: | ---: | --- | --- |
| Kannada entity and number | 59.70 | 119.65 | Yes | No |
| Hindi negation | 72.50 | 161.70 | Yes | No |
| English punctuation | 89.10 | 91.10 | No | No |
| Mixed Kannada/English | 71.85 | 78.15 | No | No |
| NFC/whitespace edge case | 61.60 | 64.85 | No | Yes, 4 changed characters |
| Hindi nukta | 57.00 | 126.80 | Yes | No |
| Kannada punctuation | 45.25 | 99.85 | Yes | No |

The edge case transforms `Café reported\r\n42 cases.` into `Café reported\n42 cases.`: NFC
composes `e` plus a combining accent, and the baseline replaces a non-breaking space and CRLF.
Raw input remains exactly unchanged in `RawInput` and `NormalizedInput.raw_text`.

## Comparison and risks

| Question | Candidate A | Candidate B |
| --- | --- | --- |
| Simplicity | Small standard-library implementation | Adds Indic NLP Library and script routing |
| Language coverage | Safe baseline for all declared inputs | Hindi and Kannada only; English/mixed reported unsupported |
| Observed output change | Unicode/whitespace edge case only | Same observed changes on current fixtures |
| Observed median runtime | 45.25–89.10 µs | 64.85–161.70 µs |
| Main risk | Whitespace canonicalization can matter to exact-text users | Indic changes may matter in untested text varieties |

No fixture showed an extra observable output change from Candidate B beyond Candidate A. This does
not prove equivalence: the fixture set is small and not a human-reviewed quality evaluation.

## Unsupported cases and failure examples

- Candidate B returns `supported=False` for declared `en` and `und`; it does not claim a successful
  Indic normalization for English or mixed-script text.
- Declared-language routing can be wrong until a separate language-identification module exists.
- The experiment has no semantic oracle, so it cannot prove meaning preservation for named entities,
  negation, or orthographic variants.
- `indic-nlp-library` adds a substantial transitive dependency set, a deployment and supply-chain
  consideration.

## Proposed decision

Keep Candidate A as the baseline and Candidate B as an experiment only. Do not select a production
algorithm yet. Before selection, obtain native-speaker review of a larger corpus; define allowed
transformations by language; measure service latency; and decide code-mixed routing.
