# RAG-2 semantic retrieval experiment

Model: `intfloat/multilingual-e5-small`, revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` (MIT), 12-layer BERT, 384 dimensions, maximum 512 tokens. Local CPU run used PyTorch 2.7.0 and Transformers 4.51.3. Artifact hashes are enforced by the adapter. No download occurs during application startup.

On the developer-authored synthetic RAG-1 fixture, actual CPU inference returned the following top document IDs (not a human-reviewed relevance benchmark). BM25 with no overlap returns no results; E5 always ranks available passages and scores are not calibrated probabilities.

| Query | BM25 top documents | E5 top documents | E5 milliseconds |
| --- | --- | --- | ---: |
| ಕರ್ನಾಟಕ | kn-1 | kn-1, kn-1, hi-1 | 23850.6 (cold load and index) |
| दिल्ली | hi-1 | hi-1, kn-1, hi-1 | 17.2 |
| students | en-1 | kn-1, en-1, hi-1 | 20.6 |
| ಶಿಕ್ಷಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ | none | kn-1, en-1, hi-1 | 20.5 |
| विद्यार्थियों को सहायता | none | en-1, kn-1, hi-1 | 21.3 |
| student scholarship | none | kn-1, en-1, hi-1 | 18.1 |
| मुंबई योजना | hi-1, hi-1 | hi-1, kn-1, hi-1 | 24.2 |
| 2025 students | hi-1, en-1 | hi-1, hi-1, en-1 | 18.3 |
| ocean penguin | none | kn-1, kn-1, en-1 | 42.3 |
| ಬೆಂಗಳೂರು Metro | kn-1 | kn-1, hi-1, kn-1 | 23.7 |

The numeric/date example ranked an unrelated 2025 passage first; the unrelated query still returned candidates. Do not infer factual relevance, truth or superiority from this tiny demonstration. Reproduce detailed scores and passage IDs with `python scripts/run_rag2_comparison.py <verified-local-model-dir>`.

Passage embeddings are cached in memory by model revision, index version, passage ID and text hash; queries are encoded anew. Oversized passages or queries are rejected explicitly at 512 tokens including prefix and special tokens; no text is silently truncated. Windowing, persistent cache, labeled evaluation, and production integration remain future work. The semantic index does not change source-admission or M4 rules.
