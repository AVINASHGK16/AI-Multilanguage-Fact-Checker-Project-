import { useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { messageForApiFailure, messageForNetworkFailure, postJson, resolveApiBaseUrl, type Json } from "./api";
import { analysisRequest, canSubmitClaim, claimIsNonPersistent, FASTTEXT_SCORE_DISCLAIMER, languageAnalysisPresentation, MAX_ANALYSIS_CHARS, MAX_CLAIM_CHARS, RequestVersion, retrievalItems, retrievalRequest, syntheticWarning, type AnalysisKind } from "./workbench";
import "./style.css";

const API = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
const SYNTHETIC_WARNING = "Synthetic test data — not verified real-world evidence.";

function useLatestRequest() {
  const versions = useRef(new RequestVersion());
  const controller = useRef<AbortController | null>(null);
  function begin() { controller.current?.abort(); const id = versions.current.next(); const next = new AbortController(); controller.current = next; return { id, signal: next.signal }; }
  return { begin, current: (id: number) => versions.current.isCurrent(id) };
}

function App() {
  const [active, setActive] = useState<"overview" | "intake" | "analysis" | "evidence">("overview");
  return <div className="shell">
    <aside className="sidebar"><Brand /><Navigation active={active} onSelect={setActive} /></aside>
    <main className="workspace"><div className="mobile-bar"><Brand /><Navigation active={active} onSelect={setActive} /></div>
      {active === "overview" && <Overview onNavigate={setActive} />}
      {active === "intake" && <ClaimIntake />}
      {active === "analysis" && <Analysis />}
      {active === "evidence" && <EvidenceExplorer />}
    </main>
  </div>;
}

function Brand() { return <div className="brand"><span className="brand-mark" aria-hidden="true">A</span><div><b>AIML-24</b><small>Research workbench</small></div></div>; }
function Navigation({ active, onSelect }: { active: string; onSelect: (value: "overview" | "intake" | "analysis" | "evidence") => void }) {
  const items: Array<["overview" | "intake" | "analysis" | "evidence", string, string]> = [["overview", "Overview", "⌂"], ["intake", "Claim intake", "＋"], ["analysis", "Analysis", "◌"], ["evidence", "Evidence explorer", "⌕"]];
  return <nav aria-label="Workbench sections">{items.map(([value, label, icon]) => <button key={value} className={active === value ? "nav-item active" : "nav-item"} onClick={() => onSelect(value)}><span aria-hidden="true">{icon}</span>{label}</button>)}</nav>;
}
function PageHeading({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) { return <header className="page-heading"><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p>{children}</p></header>; }
function Overview({ onNavigate }: { onNavigate: (value: "intake" | "analysis" | "evidence") => void }) { return <>
  <PageHeading eyebrow="DEVELOPMENT WORKBENCH" title="Multilingual evidence analysis, transparently experimental">Use the existing local experiments to inspect text handling and lexical retrieval. This workbench does not fact-check claims.</PageHeading>
  <section className="notice neutral"><b>Presentation scope</b><span>Results come only from the configured FastAPI backend. Scores, source records, and conclusions are never invented by this interface.</span></section>
  <div className="capability-grid"><Capability title="Claim intake" status="Available" copy="Submit a statement and inspect its language analysis." action={() => onNavigate("intake")} /><Capability title="Text analysis" status="Experimental" copy="Normalization, tokenization, script detection, and sentence-level language identification." action={() => onNavigate("analysis")} /><Capability title="Evidence explorer" status="Experimental" copy="Token-overlap and BM25 over the main branch's synthetic fixture corpus." action={() => onNavigate("evidence")} /></div>
  <section className="card"><h2>Not implemented or not validated</h2><div className="pending"><span>Cross-lingual semantic retrieval</span><span>Evidence evaluation</span><span>Truth verification</span><span>Citation explanations</span></div><p className="muted">These capabilities are intentionally not implied by the available controls or results.</p></section>
</>; }
function Capability({ title, status, copy, action }: { title: string; status: string; copy: string; action: () => void }) { return <section className="card capability"><div className="split"><h2>{title}</h2><span className={status === "Available" ? "status ready" : "status"}>{status}</span></div><p>{copy}</p><button className="text-button" onClick={action}>Open workspace <span aria-hidden="true">→</span></button></section>; }

function ClaimIntake() {
  const [statement, setStatement] = useState(""); const [result, setResult] = useState<Json | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false); const request = useLatestRequest();
  const [analysis, setAnalysis] = useState<Json | null>(null);
  async function submit() {
    const { id, signal } = request.begin();
    setLoading(true);
    setError(null);
    setResult(null);
    setAnalysis(null);
    try {
      const receipt = await postJson(`${API}/v1/claims`, { statement }, signal);
      if (!request.current(id)) return;
      if (!receipt.response.ok) throw new Error(messageForApiFailure(receipt.response, receipt.body));
      setResult(receipt.body);
      const spec = analysisRequest("fasttext", statement, "kn");
      const answer = await postJson(`${API}/experiments/${spec.path}`, spec.body, signal);
      if (!request.current(id)) return;
      if (!answer.response.ok) throw new Error(messageForApiFailure(answer.response, answer.body));
      setAnalysis(answer.body);
    } catch (caught) {
      if (request.current(id) && !signal.aborted) setError(messageForNetworkFailure(caught));
    } finally {
      if (request.current(id)) setLoading(false);
    }
  }
  return <><PageHeading eyebrow="EXPLICIT USER SUBMISSION" title="Claim intake">Submit a statement to see its detected language and script details.</PageHeading><section className="card form-card"><label htmlFor="claim-text">Statement <span className="required">Required</span></label><textarea id="claim-text" value={statement} onChange={(event) => setStatement(event.target.value)} maxLength={MAX_CLAIM_CHARS} placeholder="Enter a Kannada, Hindi, English, or mixed-language statement." /><div className="form-footer"><small>{statement.length.toLocaleString()} / {MAX_CLAIM_CHARS.toLocaleString()} characters · exact text is sent unchanged</small><button onClick={submit} disabled={loading || !canSubmitClaim(statement)}>{loading ? "Analyzing…" : "Submit and analyze"}</button></div></section><ApiState error={error} />{result && <section className="card success"><div className="split"><h2>Submission acknowledged</h2><span className="status ready">Accepted</span></div><dl className="details"><Detail label="Submission ID" value={result.submission_id} /><Detail label="Received (UTC)" value={result.received_at} /><Detail label="Status" value={result.status} /></dl><div className="quote"><small>Exact submitted statement</small><p>{String(result.raw_statement ?? "")}</p></div>{claimIsNonPersistent(result) && <section className="notice warning"><b>Not persisted</b><span>This acknowledgement is process-memory only. It does not create a durable queue, store a claim, or begin verification.</span></section>}<TechnicalDetails result={result} /></section>}{analysis && <AnalysisResult result={analysis} declaredLanguage={null} />}</>;
}

function Analysis() {
  const [text, setText] = useState("ಬೆಂಗಳೂರು Metro scheme ಇಂದು ಮುಚ್ಚಿಲ್ಲ."); const [kind, setKind] = useState<AnalysisKind>("fasttext"); const [language, setLanguage] = useState<"kn" | "hi">("kn"); const [result, setResult] = useState<Json | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false); const request = useLatestRequest();
  async function submit() { const { id, signal } = request.begin(); setLoading(true); setError(null); setResult(null); const spec = analysisRequest(kind, text, language); try { const answer = await postJson(`${API}/experiments/${spec.path}`, spec.body, signal); if (!request.current(id)) return; if (!answer.response.ok) { setError(messageForApiFailure(answer.response, answer.body)); return; } setResult(answer.body); } catch (caught) { if (!request.current(id) || (caught instanceof DOMException && caught.name === "AbortError")) return; setError(messageForNetworkFailure(caught)); } finally { if (request.current(id)) setLoading(false); } }
  const needsLanguage = kind === "normalize-b";
  return <><PageHeading eyebrow="EXPERIMENTAL TEXT ANALYSIS" title="Inspect the actual backend output">Unicode input is sent without trimming or rewriting. fastText operates sentence-level only; its scores are model scores, not calibrated probabilities.</PageHeading><section className="card form-card"><label htmlFor="analysis-text">Input text</label><textarea id="analysis-text" value={text} onChange={(event) => setText(event.target.value)} maxLength={MAX_ANALYSIS_CHARS} /><div className="control-grid"><label>Experiment<select value={kind} onChange={(event) => setKind(event.target.value as AnalysisKind)}><option value="normalize-a">Normalization A — conservative Unicode</option><option value="normalize-b">Normalization B — Indic NLP</option><option value="tokenize-a">Tokenization A — whitespace baseline</option><option value="tokenize-b">Tokenization B — structured Unicode</option><option value="script">Unicode script detection</option><option value="fasttext">fastText sentence language ID</option></select></label>{needsLanguage && <label>Declared language<select value={language} onChange={(event) => setLanguage(event.target.value as "kn" | "hi")}><option value="kn">Kannada (kn)</option><option value="hi">Hindi (hi)</option></select></label>}<button onClick={submit} disabled={loading || !text} className="run-button">{loading ? "Running…" : "Run analysis"}</button></div><small>{text.length.toLocaleString()} / {MAX_ANALYSIS_CHARS.toLocaleString()} characters · original input remains visible below</small></section><ApiState error={error} />{result && <AnalysisResult result={result} declaredLanguage={needsLanguage ? language : null} />}</>;
}
function AnalysisResult({ result, declaredLanguage }: { result: Json; declaredLanguage: string | null }) {
  const isFastText = result.experiment === "fasttext";
  return <section className="result-stack"><section className="card"><div className="split"><h2>Analysis result</h2><Latency value={result.latency_ns} /></div><div className="quote"><small>Original input</small><p>{String(result.raw_text ?? "")}</p></div>{result.processed_text !== undefined && <TextPair title="Processed text" text={result.processed_text} />}{result.normalized_text !== undefined && <TextPair title="Normalized text" text={result.normalized_text} />}{declaredLanguage && <Detail label="Language-specific configuration" value={declaredLanguage} />}{result.supported !== undefined && <Detail label="Supported" value={result.supported} />}{result.unsupported_reason ? <section className="notice warning"><b>Unsupported input</b><span>{String(result.unsupported_reason)}</span></section> : null}{isFastText ? <LanguageAnalysisSummary result={result} /> : result.uncertain === true && <section className="notice warning"><b>Uncertain prediction</b><span>{join(result.uncertainty_reasons) || "Review this result before using it."}</span></section>}</section>{isFastText ? null : <><DataSection title="Detected scripts and source offsets" value={result.scripts} /><DataSection title="Language candidates and model scores" value={result.candidates} note="Scores are not calibrated probabilities." /></>}<DataSection title="Raw-coordinate tokens" value={result.raw_tokens} /><DataSection title="Normalized-coordinate tokens" value={result.normalized_tokens} /><DataSection title="Transformation history" value={result.transformations} />{result.offset_warning ? <section className="notice neutral"><b>Offset note</b><span>{String(result.offset_warning)}</span></section> : null}<TechnicalDetails result={result} /></section>;
}

function LanguageAnalysisSummary({ result }: { result: Json }) {
  const presentation = languageAnalysisPresentation(result);
  return <section className="language-summary" aria-label="Language analysis summary">
    <div className="language-overview"><div><small>Detected dominant language</small><strong>{presentation.dominantLanguage}</strong></div><div><small>Code-mixing assessment</small><p>{presentation.codeMixingAssessment}</p></div></div>
    {presentation.warnings.length > 0 && <section className="notice warning"><b>Uncertain prediction</b><span>{presentation.warnings.join("; ")}</span></section>}
    <section className="language-section"><h3>Sentence-level fastText candidates</h3><p className="muted">{FASTTEXT_SCORE_DISCLAIMER}</p>{presentation.candidates.length > 0 ? <dl className="candidate-list">{presentation.candidates.map((candidate, index) => <div key={`${candidate.language ?? "missing"}-${index}`}><dt>{candidate.label}</dt><dd>{candidate.score === null ? "Score unavailable" : candidate.score.toFixed(4)}</dd></div>)}</dl> : <p className="muted">No usable language candidates were returned.</p>}</section>
    <section className="language-section"><h3>Detected writing-system spans</h3><p className="muted">These are Unicode script spans, not word-level language predictions.</p>{presentation.scriptSpans.length > 0 ? <ul className="script-spans">{presentation.scriptSpans.map((span, index) => <li key={`${span.start}-${span.end}-${index}`}><code>{span.script}</code><q>{span.text}</q><span>characters {span.start ?? "?"}–{span.end ?? "?"}</span></li>)}</ul> : <p className="muted">No writing-system spans were returned.</p>}</section>
  </section>;
}

function EvidenceExplorer() {
  const [text, setText] = useState("Karnataka government students ₹50,000"); const [candidate, setCandidate] = useState<"A" | "B">("B"); const [topK, setTopK] = useState(3); const [result, setResult] = useState<Json | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false); const request = useLatestRequest();
  async function submit() { const { id, signal } = request.begin(); setLoading(true); setError(null); setResult(null); try { const answer = await postJson(`${API}/experiments/retrieve`, retrievalRequest(text, candidate, topK), signal); if (!request.current(id)) return; if (!answer.response.ok) { setError(messageForApiFailure(answer.response, answer.body)); return; } setResult(answer.body); } catch (caught) { if (!request.current(id) || (caught instanceof DOMException && caught.name === "AbortError")) return; setError(messageForNetworkFailure(caught)); } finally { if (request.current(id)) setLoading(false); } }
  const hits = result ? retrievalItems(result) : [];
  return <><PageHeading eyebrow="EXPERIMENTAL LEXICAL RETRIEVAL" title="Evidence explorer">Runs token-overlap or BM25 against the synthetic M3-E1 corpus on this branch. Retrieval is not a truth, credibility, or citation verdict.</PageHeading><section className="notice warning"><b>Synthetic corpus</b><span>{SYNTHETIC_WARNING}</span></section><section className="card form-card"><label htmlFor="query-text">Retrieval query</label><textarea id="query-text" value={text} onChange={(event) => setText(event.target.value)} maxLength={MAX_ANALYSIS_CHARS} /><div className="control-grid retrieval-controls"><label>Candidate<select value={candidate} onChange={(event) => setCandidate(event.target.value as "A" | "B")}><option value="A">Candidate A — token overlap</option><option value="B">Candidate B — BM25</option></select></label><label>Top results<select value={topK} onChange={(event) => setTopK(Number(event.target.value))}>{[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value}</option>)}</select></label><button onClick={submit} disabled={loading || !text.trim()} className="run-button">{loading ? "Searching…" : "Search corpus"}</button></div></section><ApiState error={error} />{result && <section className="result-stack"><section className="card"><div className="split"><h2>Ranked passages</h2><Latency value={result.latency_ns} /></div><Detail label="Original query" value={result.original_query} /><Detail label="Method" value={result.method} />{syntheticWarning(result) && <section className="notice warning"><b>Synthetic corpus</b><span>{SYNTHETIC_WARNING}</span></section>}{hits.length === 0 ? <Empty title="No matching passage" copy="No synthetic passage was returned for this query. This is not evidence that a claim is false or unsupported in the real world." /> : <div className="passages">{hits.map((hit, index) => <Passage key={`${String(hit.document_id)}-${String(hit.passage_id)}`} hit={hit} rank={index + 1} />)}</div>}</section><TechnicalDetails result={result} /></section>}</>;
}
function Passage({ hit, rank }: { hit: Json; rank: number }) { const url = String(hit.url ?? ""); return <article className="passage"><div className="split"><span className="rank">#{rank}</span><span className="score">Raw score {String(hit.score ?? "—")}</span></div><h3>{String(hit.title ?? "Untitled passage")}</h3><p className="excerpt">{String(hit.excerpt ?? "")}</p><dl className="metadata"><Detail label="Document / passage" value={`${String(hit.document_id ?? "—")} / ${String(hit.passage_id ?? "—")}`} /><Detail label="Publisher" value={hit.publisher} /><Detail label="Language" value={hit.language} /><Detail label="Published" value={hit.published_at} /><Detail label="Source identifier" value={url} /></dl>{url.startsWith("synthetic://") && <small className="muted">Synthetic identifier only — not a clickable real-world citation.</small>}</article>; }

function ApiState({ error }: { error: string | null }) { return error ? <section className="notice error" role="alert"><b>Request unavailable</b><span>{error}</span></section> : null; }
function TextPair({ title, text }: { title: string; text: unknown }) { return <div className="quote"><small>{title}</small><p>{String(text)}</p></div>; }
function DataSection({ title, value, note }: { title: string; value: unknown; note?: string }) { if (!Array.isArray(value) || value.length === 0) return null; return <section className="card data-section"><h3>{title}</h3>{note && <p className="muted">{note}</p>}<div className="data-list">{value.map((item, index) => <pre key={index}>{JSON.stringify(item, null, 2)}</pre>)}</div></section>; }
function TechnicalDetails({ result }: { result: Json }) { const [copied, setCopied] = useState(false); async function copy() { try { await navigator.clipboard.writeText(JSON.stringify(result, null, 2)); setCopied(true); } catch { setCopied(false); } } return <details className="technical"><summary>Technical details and raw response</summary><div className="technical-head"><span>IDs, timing, offsets, and backend fields</span><button className="secondary-button" onClick={copy}>{copied ? "Copied" : "Copy JSON"}</button></div><pre>{JSON.stringify(result, null, 2)}</pre></details>; }
function Detail({ label, value }: { label: string; value: unknown }) { return <div><dt>{label}</dt><dd>{value === undefined || value === null || value === "" ? "—" : String(value)}</dd></div>; }
function Latency({ value }: { value: unknown }) { return <span className="latency">{typeof value === "number" ? `${(value / 1_000).toFixed(1)} µs` : "Latency unavailable"}</span>; }
function Empty({ title, copy }: { title: string; copy: string }) { return <div className="empty"><b>{title}</b><p>{copy}</p></div>; }
function join(value: unknown): string { return Array.isArray(value) ? value.map(String).join("; ") : ""; }

createRoot(document.getElementById("root")!).render(<App />);
