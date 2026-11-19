# M2-B: Factual claim detection (checkability experiment)

**Status:** Experimental. This asks whether an input appears to contain a potentially
evidence-checkable proposition. It does not decide whether anything is true.

## Output contract

`ClaimCheckabilityResult` carries the original input ID, experiment candidate, a classification,
and a rationale. It deliberately has no verdict, truth score, evidence, source, or extracted-claim
text field.

| Classification | Meaning |
| --- | --- |
| `checkable_assertion` | Appears to assert a proposition that may later be checked against evidence. |
| `checkable_question` | A question that appears to contain a potentially verifiable proposition. |
| `subjective_opinion` | Evaluative/personal wording; not treated as a factual assertion here. |
| `request_needs_context` | A request alone; a proposition requires more context. |
| `uncertain` | The experiment cannot safely categorize the input. |

No result determines truth. Evidence retrieval and verification remain later phases.

## Candidates

| Candidate | Method | Outcome |
| --- | --- | --- |
| A | Syntax-only abstention | Always `uncertain`; transparent conservative baseline. |
| B | Small configured cue lists for requests, subjective language, and factual terms in Kannada, Hindi, and English | Useful only for comparing behavior on a tiny corpus; not a general multilingual classifier. |

Neither candidate uses a model, LLM, translation, retrieval, or external API.

## Provisional evaluation

[`claim_detection_cases.json`](../../tests/fixtures/claim_detection_cases.json) contains 14
developer-authored, provisional cases: English, Kannada, Hindi, one mixed-script assertion, and
the four requested categories. The fixture is not independently human-reviewed. It intentionally
contains the configured cues, so it tests the implementation's behavior rather than generalization.

Run:

```powershell
.\.venv\Scripts\python.exe scripts\run_claim_detection_experiment.py
```

| Candidate | Exact provisional agreement | Interpretation |
| --- | ---: | --- |
| A | 1/14 | Expected abstention baseline; only the explicitly uncertain case matches. |
| B | 14/14 | Not an accuracy claim: the developer-authored cases overlap its visible cue policy. |

The measured per-item latency was only a few microseconds in the local run; it is not a deployment
benchmark. Candidate B correctly separated the supplied assertion, question, opinion, and request
examples, but has no robust handling for negation, sarcasm, embedded quotations, conditional text,
implicit claims, multi-claim input, named entities without a configured cue, Romanized Indic, or
unseen phrasings.

## Separate adversarial evaluation

[`claim_detection_adversarial_cases.json`](../../tests/fixtures/claim_detection_adversarial_cases.json)
is a separate 24-case developer-authored provisional set. It was created after Candidate B and its
cue lists were frozen; neither candidate, label, threshold, or keyword was changed for this run.
It covers opinion-wrapped assertions, factual questions, requests with embedded claims, reported
speech, negation, future/hedged statements, headline fragments, subjective statements, and short
ambiguous inputs across Kannada, Hindi, English, and mixed-script text. Its annotations are not
independent ground truth.

Run it with:

```powershell
.\.venv\Scripts\python.exe scripts\run_claim_detection_experiment.py --fixture claim_detection_adversarial_cases.json
```

| Candidate | Exact provisional agreement | Samples |
| --- | ---: | ---: |
| A | 5/24 (20.8%) | 24 |
| B | 13/24 (54.2%) | 24 |

Candidate B confusion matrix (rows are provisional expected, columns are actual):

| Expected | Actual counts |
| --- | --- |
| `checkable_assertion` (14) | `checkable_assertion` 8, `subjective_opinion` 3, `request_needs_context` 3 |
| `checkable_question` (3) | `checkable_question` 3 |
| `uncertain` (5) | `checkable_assertion` 3, `checkable_question` 1, `subjective_opinion` 1 |
| `subjective_opinion` (2) | `subjective_opinion` 2 |

| Category | Candidate B correct / total |
| --- | ---: |
| Opinion-wrapped assertion | 0/3 |
| Checkable question | 3/3 |
| Request with embedded claim | 0/3 |
| Reported speech | 3/3 |
| Negation | 3/3 |
| Future/uncertain claim | 0/3 |
| Headline fragment | 2/2 |
| Subjective statement | 2/2 |
| Ambiguous short input | 0/2 |

### Failure analysis

The three opinion-wrapped factual assertions were **false negatives**: the subjective cue wins
before the factual proposition is recognized. The three embedded-claim requests were also false
negatives because the leading request cue wins. The three hedged futures and both short fragments
are **false positives** for a checkability system that should abstain on those provisional labels:
`Scheme?` becomes a checkable question and `Beautiful.` becomes subjective opinion. These failures
are expected consequences of cue precedence, not truth or evidence errors; neither candidate
creates a verdict or evidence. Unit checks confirm both candidates leave `RawInput.text` exact and
the output contract has neither a verdict nor evidence field.

## Decision

Keep both candidates isolated. Candidate A is the honest abstention comparison. Candidate B is
useful for inspecting the contract and known failure boundaries, but **no production winner is
selected**. The adversarial 13/24 result is a **no-go for automated V1 claim classification**;
at most, it can remain an explicitly experimental/manual-inspection display. Before using claim
detection beyond the experiment, obtain native-speaker-reviewed held-out data, define annotation
guidelines for checkability, evaluate bias/error by language and code-mixing, and design a
multi-claim and abstention policy.

## Review readiness

The branch is ready for review as an **experimental checkability comparison only**. The adversarial
fixture and its 13/24 result are preserved as evaluation evidence and must not be used to tune the
existing Candidate B rules. Any future M2-C explicit-claim intake must not use Candidate B as an
automatic approval or rejection gate; see the
[M2-C design](../design/m2-c-explicit-claim-intake.md).
