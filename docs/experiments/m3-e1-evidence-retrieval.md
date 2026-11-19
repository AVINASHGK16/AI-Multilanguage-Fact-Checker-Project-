# M3-E1: Local evidence retrieval evaluation

**Status:** Experimental local lexical retrieval. This is not evidence verification, source assessment, or fact checking.

## Scope and provenance

`tests/fixtures/m3_e1_corpus.json` is a checked-in corpus of ten developer-authored synthetic passages. Every record has a stable document/passage ID, exact excerpt, language, capture date, and `provenance_verified=false`; every locator is an intentionally non-web `synthetic://` ID. It contains no crawled, licensed, or verified real-world material. The workbench must therefore show it as synthetic rather than a citation.

`tests/fixtures/m3_e1_evaluation_queries.json` freezes 16 diverse developer-authored queries and their provisional expected passage IDs before the recorded run. The annotations are not independent human-reviewed relevance ground truth. Fourteen queries have one expected passage; two deliberately have no relevant passage. Coverage includes English, Kannada, Hindi, mixed script, a cross-language query without shared vocabulary, negation, amounts, dates, similar but factually different wording, and unrelated inputs.

## Candidates and implementation review

Both candidates use the existing M2-A structured tokenizer, lowercase with Unicode `casefold`, retain the unmodified query separately, remove punctuation tokens, exclude zero-score documents, and tie-break equal scores by stable `passage_id`.

| Candidate | Formula / configuration | Observed behavior |
| --- | --- | --- |
| A | One point for each query-token type present in a passage | Transparent exact lexical overlap baseline |
| B | BM25, `k1=1.5`, `b=0.75`, corpus-average document length, `log((N-df+0.5)/(df+0.5)+1)` IDF | Frequency and length-aware lexical ranking |

BM25 documents are tokenized excerpts. IDF is computed against all ten documents and remains positive for common terms because of the `+1` form. A zero-overlap query returns `[]`, not an invented fallback passage. This is deterministic on the checked-in corpus; it has no translation, stemming, embedding, language routing, or semantic negation understanding.

The API is `POST /api/experiments/retrieve`, with UTF-8 `text`, candidate `A`/`B`, and bounded `top_k` (1–5). It validates non-whitespace queries. It returns the original query, method, corpus ID, measured latency, exact source metadata/excerpts, raw score/rank, and a synthetic, not-truth-confidence warning. The React workbench exposes both candidates and renders results as plain JSON text; it deliberately does not turn `synthetic://` IDs into clickable citations.

## Reproducible run

Run `python scripts/run_m3_e1_evaluation.py` from the project environment. Metrics use only the 14 judged queries: Recall@k is whether the expected passage appears in the top k; Precision@3 is relevant returned passages divided by three even when fewer than three results exist; MRR uses the first relevant rank. The two no-relevance queries are excluded from those ranking denominators and reported separately; a successful no-result requires an empty result set.

Observed local run on 2026-11-19 (warm process; nanosecond latency includes local corpus read and tokenization) was:

| Candidate | R@1 | R@3 | P@3 | MRR | No-result | p50 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 13/14 (92.9%) | 13/14 (92.9%) | 31.0% | 0.929 | 2/2 | 667.5 / 1261.4 µs |
| B | 12/14 (85.7%) | 13/14 (92.9%) | 31.0% | 0.893 | 2/2 | 691.1 / 900.6 µs |

Per-category R@1 was A/B: English 3/3 and 3/3; Kannada 2/2 and 1/2; Hindi 2/2 and 2/2; mixed-script 2/2 and 2/2; negation 2/2 and 2/2; quantity 1/1 and 1/1; date 1/1 and 1/1; cross-language 0/1 and 0/1. These figures are only provisional agreement on a tiny synthetic fixture, not retrieval accuracy.

## Failures and interpretation

- Both candidates missed the deliberately cross-language expected Hindi education passage for the Kannada query `ಸರ್ಕಾರ ವಿದ್ಯಾರ್ಥಿ ನೆರವು`; they instead returned a mixed-script passage due to one shared Kannada literal. Lexical retrieval cannot bridge language vocabulary.
- BM25 ranked the mixed passage above the expected Kannada education passage for the Kannada education query, despite returning that expected passage at rank two. Its R@3 therefore hides a ranking failure that R@1 exposes.
- The factually opposed query “Karnataka will give every student ₹50,000” retrieves the passage stating it will *not* give the amount. This is a relevance result, not a contradiction verdict; neither candidate understands negation or establishes truth.
- The two unrelated queries returned no result in this small corpus. That is correct here, but cannot establish real-world abstention quality.

## V1 recommendation

**No-go for real evidence retrieval; conditional demonstration-only use.** Candidate A is the more stable result on this particular frozen fixture, but neither candidate is selected for production. A multilingual embedding experiment may be justified only after a separate decision, a verified and licensed real-source corpus, source freshness/provenance policies, multilingual human relevance judgments, abuse/privacy review, and held-out cross-language evaluation. No crawler, web API, translation, model, or credibility verdict is added by M3-E1.
