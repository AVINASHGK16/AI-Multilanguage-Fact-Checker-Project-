# RAG-5 workbench and diagnostic evaluation

The workbench shows the existing evidence-level NLI result, raw uncalibrated model scores,
model revision, errors, retrieval method, and component ranks alongside source metadata and
the superseded-deadline warning. No verdict is inferred from these scores. Language identification
remains available in the separate Analysis screen. Real-source claim processing uses the
configured provider; it does not silently replace a missing E5 model.

## Retrieval evaluation

Seven frozen developer-authored synthetic queries and their passage judgments are in
`tests/fixtures/rag5_relevance.json`. Six have one labeled passage: two each in Kannada,
Hindi and English. One English query has no relevant passage and is excluded from recall,
MRR and nDCG denominators, but reported separately. These examples are not independently
reviewed and are too few and keyword-oriented to estimate real-world performance.

Actual local CPU E5 run on 2026-11-26: all methods achieved Recall@3 and Recall@5 of 1.0
for each language (2/2 positive queries per language). MRR@10 and nDCG@10 were:

| Method | Kannada n=2 MRR / nDCG | Hindi n=2 MRR / nDCG | English n=2 MRR / nDCG |
| --- | --- | --- | --- |
| BM25 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| E5 | 1.000 / 1.000 | 1.000 / 1.000 | 0.750 / 0.815 |
| Hybrid | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |

For `students`, E5 ranked a Kannada passage before the developer-labeled English passage.
For `ocean penguin`, BM25 returned no passages; E5 and hybrid returned all six despite no
labeled relevant passage. The first semantic request, including model loading and indexing,
took 40,943 ms; subsequent semantic requests took 21–38 ms and hybrid 28–35 ms. These
measurements are local and the hybrid requests benefited from the preceding semantic cache.

Reproduce detailed IDs, per-query metrics and timings with the local verified E5 artifact:

```text
python scripts/evaluate_rag5.py <local-e5-model-directory>
```

This diagnostic does not establish that any method is superior or production-ready. Real-source
admission, provenance and M4 eligibility remain separate from retrieval similarity and NLI.
