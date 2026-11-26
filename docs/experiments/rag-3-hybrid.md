# RAG-3: diagnostic hybrid retrieval

RRF uses `1/(60 + rank)` per component; candidate pool is 20 by default, bounded to 100. Scores are ranking signals, not truth probabilities. Actual CPU E5 inference used revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` on the developer-authored synthetic fixture. The following are passage identifiers, abbreviated: K1=`6131fdfdcc35ffb5:0:38`, K2=`6131fdfdcc35ffb5:40:60`, H1=`83953150467edd6a:0:29`, H2=`83953150467edd6a:31:48`, E1=`64b572a9dcb561e7:0:33`, E2=`64b572a9dcb561e7:35:77`. Expectations are developer-authored, not human-reviewed relevance labels.

| Query | Expected document | BM25 top 3 | E5 top 3 | RRF top 3 | RRF ms |
| --- | --- | --- | --- | --- | ---: |
| ಕರ್ನಾಟಕ | kn-1 | K1 | K1 K2 H2 | K1 K2 H2 | 27.4 |
| दिल्ली | hi-1 | H1 | H1 K2 H2 | H1 K2 H2 | 60.0 |
| students | en-1 | E1 | K1 E1 H1 | E1 K1 H1 | 64.2 |
| ಶಿಕ್ಷಾರ್ಥಿಗಳಿಗೆ ಸಹಾಯ | kn-1 | none | K1 E1 H1 | K1 E1 H1 | 54.6 |
| विद्यार्थियों को सहायता | hi-1 | none | E1 K1 H1 | E1 K1 H1 | 43.9 |
| student scholarship | kn-1 | none | K1 E1 H1 | K1 E1 H1 | 36.8 |
| 2025 students | en-1 | H2 E1 | H2 H1 E1 | H2 E1 H1 | 35.9 |
| मुंबई योजना | hi-1 | H2 H1 | H2 K2 H1 | H2 H1 K2 | 32.4 |
| ocean penguin | none | none | K2 K1 E2 | K2 K1 E2 | 34.1 |
| ಬೆಂಗಳೂರು Metro | kn-1 | K2 | K2 H2 K1 | K2 H2 K1 | 35.3 |

Cold semantic model loading plus indexing took 18,328 ms; warm hybrid times above were measured after semantic retrieval had populated the cache. This order is not a fair latency comparison. Hybrid returned results for an unrelated query and put a date-mismatched passage first for `2025 students`; neither score nor rank establishes relevance. Run `python scripts/run_rag3_comparison.py <local-e5-model-dir>` for full scores, component ranks and per-method latencies. No RAG-4 integration or production source eligibility is implemented here.
