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

## Decision

Keep both candidates isolated. Candidate A is the honest abstention comparison. Candidate B is
useful for inspecting the contract and known failure boundaries, but **no production winner is
selected**. Before using claim detection beyond the experiment, obtain native-speaker-reviewed
held-out data, define annotation guidelines for checkability, evaluate bias/error by language and
code-mixing, and design a multi-claim and abstention policy.
