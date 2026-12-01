import { useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { messageForApiFailure, messageForNetworkFailure, postJson, resolveApiBaseUrl, type Json } from "./api";
import { analysisRequest, canSubmitClaim, claimIsNonPersistent, FASTTEXT_SCORE_DISCLAIMER, languageAnalysisPresentation, MAX_ANALYSIS_CHARS, MAX_CLAIM_CHARS, RequestVersion, retrievalItems, retrievalRequest, syntheticWarning, type AnalysisKind } from "./workbench";
import { ClaimResult } from "./claim-result";
import "./style.css";

const API = resolveApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
const SYNTHETIC_WARNING = "Synthetic test data — not verified real-world evidence.";

function useLatestRequest() {
  const versions = useRef(new RequestVersion());
  const controller = useRef<AbortController | null>(null);
  function begin() { controller.current?.abort(); const id = versions.current.next(); const next = new AbortController(); controller.current = next; return { id, signal: next.signal }; }
  return { begin, current: (id: number) => versions.current.isCurrent(id) };
}

type WorkspacePage = "overview" | "intake" | "claim-analysis" | "analysis" | "evidence";

function App() {
  const [active, setActive] = useState<WorkspacePage>("claim-analysis");
  return <div className="app-frame">
    <header className="topbar">
      <Brand />
      <nav className="top-links" aria-label="Main navigation">
        <button className={active === "claim-analysis" ? "top-link active" : "top-link"} onClick={() => setActive("claim-analysis")}>Workspace</button>
        <button className={active === "overview" ? "top-link active" : "top-link"} onClick={() => setActive("overview")}>How it works</button>
        <button className={active === "evidence" ? "top-link active" : "top-link"} onClick={() => setActive("evidence")}>Retrieval lab</button>
      </nav>
      <div className="header-actions"><span className="research-pill"><span className="research-dot" /> Research preview</span><button className="header-cta" onClick={() => setActive("claim-analysis")}>✦ New check <span aria-hidden="true">→</span></button></div>
    </header>
    <div className="shell">
      <aside className="sidebar"><Navigation active={active} onSelect={setActive} />
        <div className="sidebar-note"><span className="sidebar-note-icon" aria-hidden="true">✧</span><strong>Evidence-first analysis</strong><p>Real sources. Transparent citations. No invented verdicts.</p><button onClick={() => setActive("overview")}>Explore the process →</button></div>
      </aside>
      <main className="workspace"><div className="mobile-bar"><Navigation active={active} onSelect={setActive} /></div>
        {active === "overview" && <Overview onNavigate={setActive} />}
        {active === "intake" && <ClaimIntake />}
        {active === "claim-analysis" && <ClaimAnalysis />}
        {active === "analysis" && <Analysis />}
        {active === "evidence" && <EvidenceExplorer />}
        <footer className="site-footer">AIML-24 · Experimental multilingual evidence analysis <span>Research prototype · Not an automated truth verdict</span></footer>
      </main>
    </div>
  </div>;
}

function Brand() { return <div className="brand"><span className="brand-mark" aria-hidden="true"><svg viewBox="0 0 32 36" width="29" height="32"><path d="M16 1 29 6v11c0 8-5 14-13 18C8 31 3 25 3 17V6L16 1Z" fill="currentColor" /><path d="m10 18 4 4 9-10" stroke="white" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" fill="none" /></svg></span><div><b>FactCheck <span>AI</span></b><small>AIML-24 · Multilingual research</small></div></div>; }
function Navigation({ active, onSelect }: { active: WorkspacePage; onSelect: (value: WorkspacePage) => void }) {
  const items: Array<[WorkspacePage, string, string]> = [["claim-analysis", "New check", "✦"], ["overview", "Dashboard", "▦"], ["intake", "Claim intake", "↗"], ["analysis", "Language lab", "◎"], ["evidence", "Retrieval lab", "◈"]];
  return <nav aria-label="Workbench sections"><span className="side-label">WORKSPACE</span>{items.map(([value, label, icon]) => <button key={value} className={active === value ? "nav-item active" : "nav-item"} onClick={() => onSelect(value)} aria-current={active === value ? "page" : undefined}><span className="nav-icon" aria-hidden="true">{icon}</span>{label}</button>)}</nav>;
}
function PageHeading({ eyebrow, title, children }: { eyebrow: string; title: string; children: ReactNode }) { return <header className="page-heading"><p className="eyebrow">{eyebrow}</p><h1>{title}</h1><p>{children}</p></header>; }
function Overview({ onNavigate }: { onNavigate: (value: "intake" | "claim-analysis" | "analysis" | "evidence") => void }) { return <>
  <PageHeading eyebrow="AIML-24 · MULTILINGUAL FACT-CHECKING RESEARCH" title="From a claim to traceable evidence">A Kannada, Hindi or English claim is matched with admitted evidence, checked for source integrity and dates, and compared with that evidence using multilingual NLI. The system reports relationships, not a final truth verdict.</PageHeading>
  <section className="demo-hero" aria-label="Presentation quick start">
    <div><p className="eyebrow">TEACHER DEMO · START HERE</p><h2>See the evidence pipeline in action</h2><p>Open Claim analysis, enter a claim, and inspect the retrieved PIB excerpts, source links, eligibility checks, and mDeBERTa predictions.</p><p className="demo-caution">Requires a running FastAPI backend, admitted local captures, and the pinned E5 and mDeBERTa model artifacts. No result is fabricated when these are unavailable.</p></div>
    <button className="demo-launch" onClick={() => onNavigate("claim-analysis")}>Open live claim analysis →</button>
  </section>
  <section className="card"><h2>How our system works</h2><div className="pipeline-steps">
    <div><strong>1 · Detect</strong><span>fastText identifies the input language.</span></div>
    <div><strong>2 · Retrieve</strong><span>BM25 + multilingual E5 find source passages; RRF combines rankings.</span></div>
    <div><strong>3 · Validate</strong><span>Source admission, capture hashes, excerpt lineage and dates are checked.</span></div>
    <div><strong>4 · Compare</strong><span>mDeBERTa assesses entailment, contradiction or neutral for eligible evidence.</span></div>
  </div></section>
  <section className="notice neutral"><b>What to explain</b><span>A high retrieval score means a passage ranked well—not that it is true. The NLI scores are uncalibrated. Outdated or pending evidence is held out before prediction.</span></section>
  <div className="capability-grid"><Capability title="Live claim analysis" status="Experimental" copy="Demonstrate admitted PIB evidence, hybrid ranks, provenance, temporal warnings and NLI outputs." action={() => onNavigate("claim-analysis")} /><Capability title="Language and script" status="Available" copy="Demonstrate fastText and Unicode-aware text processing with Kannada, Hindi or English." action={() => onNavigate("analysis")} /><Capability title="Retrieval baseline" status="Experimental" copy="Compare token overlap and BM25 on clearly labeled synthetic examples." action={() => onNavigate("evidence")} /></div>
  <section className="card"><h2>Research status and limits</h2><div className="pending"><span>Hybrid retrieval: implemented</span><span>Evidence lineage: implemented</span><span>NLI: experimental</span><span>Human-reviewed retrieval benchmark: pending</span><span>Truth verdict: not implemented</span></div><p className="muted">Only a small pilot corpus is admitted. Kannada/Hindi cross-language reliability and factual-verdict accuracy have not been established. When required local models or sources are missing, the API reports an unavailable state.</p></section>
</>; }
function Capability({ title, status, copy, action }: { title: string; status: string; copy: string; action: () => void }) { return <section className="card capability"><div className="split"><h2>{title}</h2><span className={status === "Available" ? "status ready" : "status"}>{status}</span></div><p>{copy}</p><button className="text-button" onClick={action}>Open workspace <span aria-hidden="true">→</span></button></section>; }

function ClaimIntake() {
  const [statement, setStatement] = useState(""); const [result, setResult] = useState<Json | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false); const request = useLatestRequest();
  const [analysis, setAnalysis] = useState<Json | null>(null);
  const [analysisError, setAnalysisError] = useState<string | null>(null);
  async function submit() {
    const { id, signal } = request.begin();
    setLoading(true);
    setError(null);
    setResult(null);
    setAnalysis(null);
    setAnalysisError(null);
    let accepted = false;
    try {
      const receipt = await postJson(`${API}/v1/claims`, { statement }, signal);
      if (!request.current(id)) return;
      if (!receipt.response.ok) throw new Error(messageForApiFailure(receipt.response, receipt.body));
      setResult(receipt.body);
      accepted = true;
      const spec = analysisRequest("fasttext", statement, "kn");
      const answer = await postJson(`${API}/experiments/${spec.path}`, spec.body, signal);
      if (!request.current(id)) return;
      if (!answer.response.ok) throw new Error(messageForApiFailure(answer.response, answer.body));
      setAnalysis(answer.body);
    } catch (caught) {
      if (request.current(id) && !signal.aborted) {
        if (accepted) setAnalysisError("Language analysis is temporarily unavailable.");
        else setError(messageForNetworkFailure(caught));
      }
    } finally {
      if (request.current(id)) setLoading(false);
    }
  }
  return <><PageHeading eyebrow="EXPLICIT USER SUBMISSION" title="Claim intake">Submit a statement to see its detected language and script details.</PageHeading><section className="card form-card"><label htmlFor="claim-text">Statement <span className="required">Required</span></label><textarea id="claim-text" value={statement} onChange={(event) => setStatement(event.target.value)} maxLength={MAX_CLAIM_CHARS} placeholder="Enter a Kannada, Hindi, English, or mixed-language statement." /><div className="form-footer"><small>{statement.length.toLocaleString()} / {MAX_CLAIM_CHARS.toLocaleString()} characters · exact text is sent unchanged</small><button onClick={submit} disabled={loading || !canSubmitClaim(statement)}>{loading ? "Analyzing…" : "Submit and analyze"}</button></div></section><ApiState error={error} />{result && <section className="card success"><div className="split"><h2>Submission acknowledged</h2><span className="status ready">Accepted</span></div><dl className="details"><Detail label="Submission ID" value={result.submission_id} /><Detail label="Received (UTC)" value={result.received_at} /><Detail label="Status" value={result.status} /></dl><div className="quote"><small>Exact submitted statement</small><p>{String(result.raw_statement ?? "")}</p></div>{claimIsNonPersistent(result) && <section className="notice warning"><b>Not persisted</b><span>This acknowledgement is process-memory only. It does not create a durable queue, store a claim, or begin verification.</span></section>}<TechnicalDetails result={result} /></section>}{analysisError && <p>{analysisError}</p>}{analysis && <AnalysisResult result={analysis} declaredLanguage={null} />}</>;
}


const EXAMPLE_CLAIMS = [
  { language: "English", code: "en", label: "NMMSS scholarship", text: "The National Means-cum-Merit Scholarship Scheme (NMMSS) provides an annual scholarship of ₹12,000 to eligible students." },
  { language: "हिन्दी", code: "hi", label: "PM Vidyalaxmi", text: "पीएम विद्यालक्ष्मी योजना मेधावी छात्रों को वित्तीय सहायता प्रदान करती है।" },
  { language: "ಕನ್ನಡ", code: "kn", label: "NMMSS scholarship", text: "NMMSS ಯೋಜನೆಯಡಿ ಅರ್ಹ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ವರ್ಷಕ್ಕೆ ₹12,000 ವಿದ್ಯಾರ್ಥಿವೇತನ ನೀಡಲಾಗುತ್ತದೆ." },
] as const;

function ClaimAnalysis() {
  const [statement, setStatement] = useState<string>(EXAMPLE_CLAIMS[0].text);
  const [claimLanguage, setClaimLanguage] = useState<"en" | "hi" | "kn" | "und">("en");
  const [result, setResult] = useState<Json | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const request = useLatestRequest();
  async function submit() {
    const { id, signal } = request.begin();
    setLoading(true); setError(null); setResult(null);
    try {
      const answer = await postJson(API + "/v1/claims/process", { statement, retrieval_mode: "real_source", claim_language: claimLanguage }, signal);
      if (!request.current(id)) return;
      if (!answer.response.ok) { setError("Analysis temporarily unavailable. Please try again."); return; }
      setResult(answer.body);
    } catch (caught) {
      if (!request.current(id) || (caught instanceof DOMException && caught.name === "AbortError")) return;
      setError("Analysis temporarily unavailable. Please try again.");
    } finally { if (request.current(id)) setLoading(false); }
  }
  return <div className="check-page">
    <div className="workspace-heading"><div><p className="eyebrow">MULTILINGUAL EVIDENCE WORKSPACE</p><h1>Fact-checking workspace<span className="heading-sparkle" aria-hidden="true">✦</span></h1><p>Explore claims in Kannada, Hindi and English with traceable evidence and clear limitations.</p></div><span className="workspace-tag"><span aria-hidden="true">●</span> Experimental analysis</span></div>
    <section className="claim-composer" aria-label="Claim checker">
      <div className="composer-title"><span className="composer-icon" aria-hidden="true">✎</span><div><h2>Check a claim</h2><p>Enter a statement to compare it with admitted source evidence.</p></div></div>
      <label className="visually-hidden" htmlFor="process-claim">Your claim</label>
      <textarea id="process-claim" value={statement} onChange={(event) => { setStatement(event.target.value); setResult(null); setError(null); }} maxLength={MAX_CLAIM_CHARS} placeholder="Enter a claim in Kannada, Hindi or English…" disabled={loading} />
      <div className="language-selector-row"><label htmlFor="claim-language">Claim language <select id="claim-language" value={claimLanguage} disabled={loading} onChange={(event) => { setClaimLanguage(event.target.value as "en" | "hi" | "kn" | "und"); setResult(null); }}><option value="en">English</option><option value="hi">हिन्दी · Hindi</option><option value="kn">ಕನ್ನಡ · Kannada</option><option value="und">Unknown / mixed</option></select></label><span>Explicit language hint for NLI; this is not automatic language detection.</span></div>
      <div className="composer-bottom"><div className="composer-helper"><span>{statement.length.toLocaleString()} / {MAX_CLAIM_CHARS.toLocaleString()} characters</span><span className="exact-text-note">Original text stays unchanged</span></div><button className="primary-action" onClick={submit} disabled={loading || !canSubmitClaim(statement)}>{loading ? "Analyzing evidence…" : "✦ Analyze claim →"}</button></div>
      <div className="examples-row" aria-label="Try an example"><span>Try an example:</span>{EXAMPLE_CLAIMS.map(example => <button type="button" key={example.language} disabled={loading} onClick={() => {setStatement(example.text); setClaimLanguage(example.code); setResult(null); setError(null);}}>{example.language} <span>· {example.label}</span></button>)}</div>
    </section>
    <section className="pipeline-card" aria-label="Analysis process">
      <div className="pipeline-caption"><div><span className="pipeline-symbol" aria-hidden="true">✧</span><div><strong>How evidence is assessed</strong><p>{loading ? "Processing your claim with the configured local models…" : result ? "Response received. Review the evidence and its limitations below." : "Each stage uses real backend results; no conclusion is generated in advance."}</p></div></div><span className="process-state">{loading ? "Processing" : result ? "Response received" : "Ready to analyze"}</span></div>
      <div className="process-track">{[["01", "Read claim"], ["02", "Find sources"], ["03", "Verify evidence"], ["04", "Compare text"]].map(([step, label]) => <div className="process-step" key={step}><span>{step}</span><strong>{label}</strong></div>)}</div>
    </section>
    <ApiState error={error} />
    {result ? <div className="analysis-columns"><div className="primary-results"><ClaimResult result={result} /><TechnicalDetails result={result} /></div><aside className="support-column">
      <section className="card explainer-card"><div className="aside-heading"><span aria-hidden="true">✦</span><h2>Reading your result</h2></div><p>We show what the available evidence says, not an automatic true-or-false decision.</p><div className="legend-list"><div><span className="legend-dot green" /><strong>Evidence suggests support</strong><small>A model classified an eligible source passage as entailment.</small></div><div><span className="legend-dot amber" /><strong>More evidence needed</strong><small>The available passages are missing, outdated, uncertain or insufficient.</small></div><div><span className="legend-dot purple" /><strong>Conflicting evidence</strong><small>Eligible sources produce inconsistent NLI relationships.</small></div></div></section>
      <section className="card research-card"><span className="research-icon" aria-hidden="true">⌁</span><h2>Why sources matter</h2><p>Source identity, capture integrity and historical applicability are checked before the NLI model runs.</p><div className="research-card-foot">Scores are not truth probabilities.</div></section>
    </aside></div> : <section className="pre-result-help"><div><span aria-hidden="true">◎</span><strong>Evidence you can inspect</strong><p>Original passages, publication details and links to their publishers.</p></div><div><span aria-hidden="true">◇</span><strong>Built-in safeguards</strong><p>Unverified, outdated or unrelated evidence cannot silently become a factual verdict.</p></div></section>}
    <details className="technical sandbox-panel"><summary>Research sandbox (advanced)</summary><NLISandbox /></details>
  </div>;
}

function NLISandbox() { const [evidence, setEvidence] = useState("The student is eligible for assistance."); const [claim, setClaim] = useState("A student is eligible for assistance."); const [result, setResult] = useState<Json | null>(null); const [error, setError] = useState<string | null>(null); const [loading, setLoading] = useState(false); async function submit() { setLoading(true); setError(null); setResult(null); try { const answer = await postJson(`${API}/v1/experiments/nli-sandbox`, { evidence_passage: evidence, claim }, new AbortController().signal); if (!answer.response.ok) { setError(messageForApiFailure(answer.response, answer.body)); return; } setResult(answer.body); } catch (caught) { setError(messageForNetworkFailure(caught)); } finally { setLoading(false); } } return <section className="card form-card"><h2>Experimental NLI sandbox</h2><section className="notice warning"><b>Unverified user-provided text</b><span>Manually entered evidence is not a source admission. The model output is experimental and never a factual verdict.</span></section><label htmlFor="sandbox-evidence">Evidence passage</label><textarea id="sandbox-evidence" value={evidence} onChange={(event) => setEvidence(event.target.value)} maxLength={MAX_CLAIM_CHARS} /><label htmlFor="sandbox-claim">Claim</label><textarea id="sandbox-claim" value={claim} onChange={(event) => setClaim(event.target.value)} maxLength={MAX_CLAIM_CHARS} /><button onClick={submit} disabled={loading || !canSubmitClaim(evidence) || !canSubmitClaim(claim)}>{loading ? "Running model…" : "Run experimental NLI"}</button><ApiState error={error} />{result && <section className="result-stack"><dl className="details"><Detail label="Status" value={result.status} /><Detail label="Relation" value={result.relation} /><Detail label="Model" value={result.model_identifier} /><Detail label="Version" value={result.model_version} /></dl><DataSection title="Raw model scores (not calibrated probabilities)" value={Object.entries(result.scores ?? {}).map(([label, score]) => ({ label, score }))} /><p className="muted">{String(result.warning ?? "")}</p><TechnicalDetails result={result} /></section>}</section>; }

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

function ApiState({ error }: { error: string | null }) { return error ? <section className="notice error" role="alert"><b>Analysis temporarily unavailable</b><span>Analysis temporarily unavailable. Please try again.</span></section> : null; }
function TextPair({ title, text }: { title: string; text: unknown }) { return <div className="quote"><small>{title}</small><p>{String(text)}</p></div>; }
function DataSection({ title, value, note }: { title: string; value: unknown; note?: string }) { if (!Array.isArray(value) || value.length === 0) return null; return <section className="card data-section"><h3>{title}</h3>{note && <p className="muted">{note}</p>}<div className="data-list">{value.map((item, index) => <pre key={index}>{JSON.stringify(item, null, 2)}</pre>)}</div></section>; }
function TechnicalDetails({ result }: { result: Json }) { const [copied, setCopied] = useState(false); async function copy() { try { await navigator.clipboard.writeText(JSON.stringify(result, null, 2)); setCopied(true); } catch { setCopied(false); } } return <details className="technical"><summary>Advanced details</summary><div className="technical-head"><span>IDs, timing, offsets, and backend fields</span><button className="secondary-button" onClick={copy}>{copied ? "Copied" : "Copy JSON"}</button></div><pre>{JSON.stringify(result, null, 2)}</pre></details>; }
function Detail({ label, value }: { label: string; value: unknown }) { return <div><dt>{label}</dt><dd>{value === undefined || value === null || value === "" ? "—" : String(value)}</dd></div>; }
function Latency({ value }: { value: unknown }) { return <span className="latency">{typeof value === "number" ? `${(value / 1_000).toFixed(1)} µs` : "Latency unavailable"}</span>; }
function Empty({ title, copy }: { title: string; copy: string }) { return <div className="empty"><b>{title}</b><p>{copy}</p></div>; }
function join(value: unknown): string { return Array.isArray(value) ? value.map(String).join("; ") : ""; }

createRoot(document.getElementById("root")!).render(<App />);
