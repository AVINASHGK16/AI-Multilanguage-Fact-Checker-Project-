# M1-E3: fastText language identification

**Status:** Implemented experimental adapter; production suitability remains unapproved.
**Date:** 2026-11-18

## Implementation

`fasttext_adapter.py` loads the official compact fastText language-ID artifact once and reuses it
for sentence-level predictions. It passes `RawInput.text` directly to the model; raw text is not
replaced and no word-level language labels are claimed. Independent Unicode script detection
reports Kannada, Devanagari, and Latin spans. Script evidence can flag code mixing but does not
override fastText's sentence prediction.

The result includes input ID, dominant language, up to three labels/scores, script spans,
code-mixing indicators, uncertainty reasons, model identifier, and inference latency. Labels beyond
the initial `kn`/`hi`/`en` scope are preserved. Scores are ranking scores, not calibrated
probabilities. Scores below 0.60 are marked uncertain as an unvalidated engineering heuristic.

## Model setup

| Property | Value |
| --- | --- |
| Artifact | `lid.176.ftz` |
| Source | `https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.ftz` |
| SHA-256 | `8f3472cfe8738a7b6099e8e999c3cbfae0dcd15696aac7d7738a8039db603e83` |
| Observed size | 938,013 bytes (about 917 KiB) |
| Coverage | 176 labels, including `kn`, `hi`, and `en` |
| License | CC BY-SA 3.0 |
| Binding | `fasttext-wheel` 0.9.2, standard `fasttext` API |

Run this explicit, checksum-verifying command from the repository root:

```powershell
uv run python scripts/setup_fasttext_model.py
```

The model goes to ignored `.aiml24/models/`; CI never downloads it. Missing or unloadable models
raise `ModelArtifactError`. The upstream `fasttext` source package could not build on this Windows
machine without C++ Build Tools, so the prebuilt Windows-compatible binding is used. Its current
implementation requires `numpy<2`, which is pinned for its NumPy 1.x API compatibility.

## Handcrafted evaluation

The 10 cases in `tests/fixtures/fasttext_evaluation_cases.json` are handcrafted—not independently
human-reviewed—and cover native Kannada/Hindi/English, mixed sentences, romanized Indic, short
ambiguity, misspelled English in Kannada, negation, amounts, dates, and a named entity.

| Measure | Observed result |
| --- | --- |
| Exact dominant-label agreement | 8/10 handcrafted cases |
| Native Kannada/Hindi/English | 3/3 correct |
| Mixed Kannada/Hindi | 2/2 correct, both uncertain/code-mixed |
| Romanized Kannada/Hindi | 0/2; both predicted `en`, scores 0.3887 / 0.5343, uncertain |
| Median prediction latency | 18.30–42.90 µs, excluding initial model load |
| Peak Python allocation | 1.82–2.75 KiB per prediction; not process RSS |

The cached model avoids repeated loading. Process RSS and target-container memory remain unmeasured.
The model only accepts a single line: newline-containing raw text raises its native error rather
than being destructively altered.

## Deployment and decision

Windows needs a compatible 64-bit Python wheel. Linux containers need a compatible runtime and an
explicitly provisioned or mounted, checksum-verified artifact; CPU-only inference was used. No GPU,
paid API, LLM, translation, retrieval, spelling correction, or claim decomposition was added.

fastText is owner-selected for further sentence-level evaluation, not approved for production.
Before release, assess independently native-speaker-reviewed held-out data, calibration,
romanization/code-mixing error rates, process RSS, container footprint, and abstention policy.
