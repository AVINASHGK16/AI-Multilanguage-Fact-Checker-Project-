# AIML-24 experimental architecture

The local system accepts explicit Kannada, Hindi and English claims. It does not establish truth,
provide production fact-checking accuracy, or use an LLM, database, translator or autonomous agent.
Language identification, retrieval and NLI remain experimental.

```text
React workbench -> FastAPI -> explicit claim -> M7 synchronous coordinator
    |                                             |
    +-> fastText + Unicode script experiments     +-> admitted PIB -> BM25 + E5 -> RRF
                                                        -> M4 provenance, integrity, time
                                                        -> eligible exact passage -> mDeBERTa NLI
```

When E5 is configured, the real-source provider uses hybrid ranking; otherwise its configured
lexical provider uses BM25. Synthetic experiments are separate and never become admitted evidence.
The provider verifies human admission, reuse-review state, capture hash and exact excerpt. M4 checks
provenance, integrity and publication-time eligibility independently of ranking. Historical or
ambiguous sources need review and do not reach NLI. Ranking does not establish semantic relevance.

The NLI adapter receives exact evidence as premise and the original claim as hypothesis. It returns
an experimental relation, scores, model identity and status, not a supported/refuted verdict.
The separate manual NLI sandbox never admits user-provided evidence. Missing sources or models
produce explicit unavailable states. No model downloads occur at runtime.

E5 windowing retains exact source slices and offsets into the admitted parent excerpt, with stable
IDs and hashes. The full parent capture is checked before slicing; M4 assesses the precise returned
slice. Each slice stays inside its source document and is checked against E5's token limit without
truncation. The NLI adapter separately enforces its own paired-input limit.

FastText gives a sentence-level model label and uncalibrated score; Unicode script spans are not
word-level language predictions. The workbench retains raw inputs and exposes technical details.
Claim intake acknowledgments and processing results are not persisted.

`input_understanding` owns text handling; `retrieval` ranks candidates; `evidence_evaluation` owns
M4 and the model-independent NLI protocol; `orchestration` connects them; `workbench.api` owns
HTTP validation. Typed contracts in `aiml24.contracts` remain separate from model artifacts.
No result should imply that a source is true merely because its provenance was admitted.
Local captures are not redistributed. Research datasets require independent review and split
control. See [RAG-6 readiness](docs/experiments/rag-6-readiness.md) for setup and constraints.
