# M3-E1: Local evidence retrieval prototype

**Status:** Experimental local lexical retrieval. The checked-in corpus is synthetic algorithm
test data, not real-world evidence, citations, or verified government material.

## Corpus and provenance

`tests/fixtures/m3_e1_corpus.json` contains ten stable synthetic passages with document/passage
IDs, `synthetic://` URLs, titles, publisher, exact excerpts, language, capture date, and explicit
`provenance_verified=false`. No document is downloaded or crawled at runtime. The synthetic corpus
exists because no external excerpt is represented without source verification.

## Candidates and contract

Candidate A ranks token overlap; Candidate B uses a small in-process BM25 calculation. Both reuse
the M2-A structured tokenizer, preserve the original query separately, filter zero-score passages,
and tie-break by stable passage ID. Results contain the source metadata, exact excerpt, raw
retrieval score/rank, corpus ID, and latency. Scores are retrieval scores, never truth confidence.

`POST /api/experiments/retrieve` accepts `text`, candidate `A`/`B`, and `top_k` 1–5. It is
development-only and does not retrieve from M2-C1 submissions by ID or generate queries from M2-C2.

## Initial findings and limitations

Unit/API checks confirm deterministic ranking, passage-ID/provenance integrity, Unicode queries,
and no-result behavior. Cross-language lexical matches fail unless literal vocabulary overlaps;
there is no translation or embedding fallback. Memory is limited to the ten-passage JSON corpus;
latency is measured per request but no production benchmark is claimed.

V1 decision: **inadequate for evidence retrieval beyond controlled demonstrations**. A future
multilingual embedding experiment may be justified only after a verified, licensed corpus and
independent relevance labels are available.
