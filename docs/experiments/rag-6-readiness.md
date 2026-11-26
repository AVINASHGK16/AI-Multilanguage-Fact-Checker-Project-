# RAG-6 research readiness

## Experimental capabilities

The React/FastAPI workbench exposes sentence-level fastText, Unicode scripts, BM25, pinned
multilingual E5, RRF hybrid ranking, M4 source/time eligibility, synchronous M7 processing and
optional evidence-level mDeBERTa NLI. Results are experimental and are not fact-checking verdicts.
The source-admission boundary is independent of retrieval similarity. Pending and withdrawn records
are excluded; outdated records are flagged and held from NLI. The admitted PIB pilot contains two
small English excerpts, not a representative corpus. See `ARCHITECTURE.md` for the data flow.

## Reproduced diagnostic (2026-11-26)

The unchanged `tests/fixtures/rag5_relevance.json` contains seven developer-authored synthetic
queries: two Kannada, two Hindi, two English with one expected passage each, and one English
no-relevant query. Re-running `scripts/evaluate_rag5.py` with the pinned real local E5 yielded
Recall@3 6/6 for BM25, E5 and hybrid on positive queries; English E5 MRR was 0.75 (2 cases), all
other language/method MRR values 1.0 (2 cases each). These are provisional diagnostic agreements,
not independently reviewed accuracy. Cold E5 retrieval took 37.1 seconds initially and 20.1
seconds on the final-code rerun on this machine.
For `ocean penguin`, BM25 returned zero and E5/hybrid each returned all six unrelated passages.
The ranker has no validated relevance abstention; a positive RRF score is not factual confidence.

The separate ten-query RAG-3 diagnostic was also rerun with actual E5. `2025 students` ranked a
Hindi 2025 passage above the English developer-expected passage for all three methods; lexical
number overlap can dominate entity and context. `मुंबई योजना` ranked a Hindi passage from the same
small synthetic document, which does not establish that Mumbai is the correct entity. The Hindi
paraphrase ranked an English passage ahead of the developer-expected Hindi document for E5 and
hybrid; the Kannada paraphrase ranked its expected Kannada document first. These judgments are
developer expectations, and the small source collection cannot resolve real-world relevance.
The real PIB browser smoke on the merged predecessor returned English evidence for a Kannada
claim because only English records were admitted; mDeBERTa returned entailment, not a truth verdict.
Two additional unlabeled synthetic probes were run with the actual E5 model. For `Students receive
₹50,000 in 2026`, BM25 and hybrid ranked the ₹12,000 English passage first, while E5 ranked an
unrelated Hindi 2026 passage first and the ₹12,000 passage second. The different amount might be
relevant contradictory evidence; ranking alone cannot decide that. For `Chennai students scheme
2025`, BM25 and hybrid ranked the Mumbai 2025 passage first, while E5 ranked a Delhi 2026 passage
first. These probes are not reviewed relevance labels; no numerical mismatch accuracy is claimed.

## Long passages

For the PIB hybrid provider, the existing exact paragraph index is split only when its configured
E5 tokenizer says a paragraph exceeds 512 tokens including prefix and special tokens. Contiguous
windows retain their parent passage ID, document-relative character offsets and SHA-256 hash. The
full admitted excerpt and its capture hash are validated first; each window is checked as an exact
slice and M4 receives that exact text. A normal single-paragraph passage retains its existing ID.
The external NLI adapter separately rejects an oversized premise/hypothesis pair. Windowing is
non-overlapping, so context at window boundaries may be lost; retrieval quality and computational
cost on long documents require future evaluation. No source boundary is crossed. Standalone
semantic search scores each window and uses the maximum window similarity as the parent paragraph's
score, retaining its original ID. This aggregation is a retrieval heuristic, not a probability.

The actual pinned local E5 tokenizer split an 80-repetition Kannada/Hindi/English paragraph into
three windows; their concatenation exactly reconstructed the indexed paragraph, each fit the token
budget, and a real 384-dimensional embedding was produced. This checks mechanics, not relevance.
With the existing locally retained PIB captures, a real coordinator run for an NMMSS ₹12,000
claim retrieved `pib-2323830-en-p1` and `pib-2295776-en-p1`. The first passed M4 and the real
mDeBERTa adapter returned entailment (raw score 0.99786); the second remained `needs_review` as
potentially outdated and did not enter NLI. These are individual experimental outputs, not
verification of the claim or a benchmark. No real admission record was changed.

## Review and abstention

The [independent annotation protocol](../research/rag6-annotation-protocol.md) and blank CSV
template specify language-qualified independent double review, adjudication, no-evidence cases,
and source-family split controls. There are currently zero independently reviewed RAG-6 labels.
The checker only validates worksheet structure; people must validate independence, qualification,
licensing, near-duplicate separation, and complete-corpus no-evidence judgments.

## Local configuration

Install the project environment with `uv sync --all-groups` and frontend with `npm ci`. For local
model inference use an isolated compatible environment containing the project, torch and
transformers. Set the following explicitly before starting the API; paths are examples, not model
downloads:

The observed local CPU run used Python 3.12.10, PyTorch 2.7.0+cpu and Transformers 4.51.3;
frontend checks ran with Node 26.13.0 and npm 11.20.0. These are observations, not a claim that
every platform or package combination is supported. Preserve the pinned model revision and hashes.

```powershell
$env:PYTHONPATH = 'src'
$env:AIML24_M3_E2_CORPUS = 'C:\path\to\reviewed-manifest.json'
$env:AIML24_M3_E2_CAPTURE_ROOT = 'C:\path\to\local-capture-root'
$env:AIML24_E5_MODEL = 'C:\path\to\verified-multilingual-e5-small'
$env:AIML24_M5_PROJECT = 'C:\path\to\multilingual-nli'
$env:AIML24_M5_CHECKPOINT = 'C:\path\to\mdeberta-checkpoint'
$env:AIML24_FASTTEXT_MODEL = 'C:\path\to\lid.176.ftz'
python -m uvicorn aiml24.workbench.api:app --host 127.0.0.1 --port 8000
# In a second terminal:
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open the workbench and submit a claim in Claim analysis. Check the passage IDs, raw ranks,
source URL, eligibility, NLI status, uncalibrated scores and temporal warnings. A missing E5
configured path yields retrieval unavailable; if E5 is not configured, the configured lexical
provider is used. An unavailable mDeBERTa checkpoint returns unavailable, not neutral. A missing
admitted corpus is corpus-not-ready. Raw captures and large models are not committed.

## Dependency audit

Before the RAG-6 update, `npm audit --include=dev` identified one high-severity direct Vite 6.2.7
development dependency, including [arbitrary file read via dev-server WebSocket](https://github.com/advisories/GHSA-p9ff-h696-f583)
and [Windows editor command handling](https://github.com/advisories/GHSA-587h-7wmj-h5pm).
Vite is build/development tooling, not a shipped React runtime dependency; exposing a dev server
can nevertheless make the findings consequential. Updating within Vite 6 to 6.4.6 resolved the
audit: `npm audit --include=dev` reported zero findings. This audit reflects registry data at the
time of the check and is not a complete security assessment.
