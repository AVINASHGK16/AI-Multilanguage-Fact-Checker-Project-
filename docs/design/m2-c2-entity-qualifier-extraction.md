# M2-C2 design: Entity and qualifier extraction

**Status:** Initial deterministic span experiment. It extracts only configured text literally
present in a submitted statement; it does not supply missing actor, time, population, amount, or
polarity details.

For `ಕರ್ನಾಟಕ ಸರ್ಕಾರವು 2027ರಲ್ಲಿ ಎಲ್ಲಾ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ₹50,000 ನೀಡುವುದಿಲ್ಲ.`, the initial result
contains source-linked actor, year, population, amount, and negation fields. Each records literal
text and half-open character offsets into the exact raw statement. Unmatched fields are absent,
not guessed. This does not decide truth, resolve entities, normalize currencies, interpret scope,
or formulate a search query.

## Local adversarial validation

The frozen extractor was run against 28 separate developer-authored provisional cases spanning
Kannada, Hindi, English, and mixed-script inputs. It covers repeated fields, Kannada suffixes,
Hindi boundaries, dates/numbers, absent entities, negation and double negation, eligibility
exceptions, named entities, punctuation, and unsupported currency forms. This is annotation
agreement, not real-world extraction accuracy.

```powershell
.\.venv\Scripts\python.exe scripts\run_m2_c2_evaluation.py --details
```

| Measure | Result |
| --- | ---: |
| Raw text preserved | 28/28 |
| Offset reconstruction invariant | 28/28 |
| Exact-span cases | 26/28 (92.9%) |
| Provisional span precision | 75/77 (97.4%) |
| Provisional span recall | 75/75 (100%) |

Per-category exact agreement was 100% for core, mixed-script, repeated spans, Unicode suffixes,
missing-entity, negation-scope, exception/eligibility, and named-entity cases. Ambiguous-number
cases were 2/3 and unsupported-currency cases 3/4.

### Representative failures and semantic limits

- `12/05/2027` yields an unexpected literal `year=2027`; the extractor does not know it is part
  of a date.
- `₹50 ಲಕ್ಷ` yields an unexpected `amount=₹50`; it cannot interpret Indian magnitude terms.
- Negation spans do not establish what is negated, and double negation is merely two literal spans.
- Exception text such as `except final-year students` is not captured as eligibility scope.
- Named locations are not resolved, and no actor/jurisdiction relationship is inferred.

Every detailed runner row records expected and actual spans with exact offsets, missing and
unexpected spans, raw preservation, offset reconstruction, and the shared statement that no
semantic interpretation is supported. The V1 recommendation is **experimental display only**:
literal spans may be shown with their offsets, but must not be represented as complete semantic
claim understanding or directly converted into evidence-search queries.

Before expansion, define native-speaker-reviewed annotations, code-mixed coverage, entity
disambiguation, semantic scope, and how source spans become evidence-search queries.
