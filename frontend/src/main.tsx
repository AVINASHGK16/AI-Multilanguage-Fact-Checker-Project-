import { useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { messageForApiFailure, readJsonResponse, type Json } from "./api";
import "./style.css";

const API = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

function App() {
  const [text, setText] = useState("ಬೆಂಗಳೂರು Metro scheme ಇಂದು ಮುಚ್ಚಿಲ್ಲ.");
  const [kind, setKind] = useState("fasttext");
  const [indicLanguage, setIndicLanguage] = useState("kn");
  const [result, setResult] = useState<Json | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const activeRequest = useRef(0);
  const controller = useRef<AbortController | null>(null);
  const normalization = kind.startsWith("normalize");
  const tokenization = kind.startsWith("tokenize");
  const retrieval = kind.startsWith("retrieve");

  async function submit() {
    const requestId = activeRequest.current + 1;
    activeRequest.current = requestId;
    controller.current?.abort();
    const nextController = new AbortController();
    controller.current = nextController;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const endpoint = normalization ? "normalize" : tokenization ? "tokenize" : retrieval ? "retrieve" : "language";
      const requestBody = normalization
        ? { text, candidate: kind.endsWith("b") ? "B" : "A", language: indicLanguage }
        : tokenization
          ? { text, candidate: kind.endsWith("b") ? "B" : "A" }
          : retrieval
            ? { text, candidate: kind.endsWith("b") ? "B" : "A", top_k: 3 }
          : { text, experiment: kind };
      const response = await fetch(`${API}/api/experiments/${endpoint}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, signal: nextController.signal,
        body: JSON.stringify(requestBody),
      });
      const body = await readJsonResponse(response);
      if (requestId !== activeRequest.current) return;
      if (!response.ok) { setError(messageForApiFailure(response, body)); setResult(body); return; }
      setResult(body);
    } catch (caught) {
      if (requestId !== activeRequest.current) return;
      if (caught instanceof DOMException && caught.name === "AbortError") return;
      setError(caught instanceof Error ? caught.message : "Unexpected API error.");
    } finally {
      if (requestId === activeRequest.current) setLoading(false);
    }
  }

  return <main><header><p className="eyebrow">AIML-24 / DEVELOPMENT ONLY</p><h1>Multilingual Experiment Workbench</h1><p>Runs existing normalization, tokenization, language-ID, and synthetic retrieval experiments. It does not fact-check claims.</p></header><section className="panel"><label>Input text<textarea value={text} onChange={e => setText(e.target.value)} maxLength={10000} /></label><div className="controls"><label>Experiment<select value={kind} onChange={e => setKind(e.target.value)}><option value="normalize-a">Normalization A — conservative Unicode</option><option value="normalize-b">Normalization B — Indic NLP</option><option value="tokenize-a">Tokenization A — whitespace baseline</option><option value="tokenize-b">Tokenization B — structured Unicode</option><option value="script">Unicode script detection</option><option value="fasttext">fastText sentence language ID</option><option value="retrieve-a">Retrieval A — token overlap (synthetic corpus)</option><option value="retrieve-b">Retrieval B — BM25 (synthetic corpus)</option></select></label>{kind === "normalize-b" && <label>Indic NLP language<select value={indicLanguage} onChange={e => setIndicLanguage(e.target.value)}><option value="kn">Kannada (kn)</option><option value="hi">Hindi (hi)</option></select></label>}<button onClick={submit} disabled={loading || !text}>{loading ? "Running…" : "Run experiment"}</button></div></section>{error && <section className="error"><strong>Experiment unavailable</strong><p>{error}</p></section>}{result && <section className="results"><div className="summary"><h2>Backend result</h2><p><b>Original:</b> {String(result.raw_text ?? result.original_query ?? "")}</p>{result.processed_text !== undefined && <p><b>Processed:</b> {String(result.processed_text)}</p>}{result.normalized_text !== undefined && <p><b>Normalized:</b> {String(result.normalized_text)}</p>}<p><b>Supported:</b> {String(result.supported ?? "not applicable")}</p>{result.unsupported_reason !== undefined && <p><b>Unsupported reason:</b> {String(result.unsupported_reason ?? "none")}</p>}<p><b>Language configuration:</b> {normalization ? (kind.endsWith("b") ? indicLanguage : "all inputs") : "not applicable"}</p>{retrieval && <p><b>Retrieval method:</b> {String(result.method)}</p>}<p><b>Latency:</b> {Number(result.latency_ns ?? 0) / 1000} µs</p>{result.dominant_language !== undefined && <p><b>Dominant language:</b> {String(result.dominant_language ?? "unresolved")}</p>}</div>{result.limitations !== undefined && <p className="warning">{String(result.limitations)} Synthetic identifiers are not real-world citations.</p>}<ResultList title="Retrieved passages" value={result.results}/><ResultList title="Raw-coordinate tokens" value={result.raw_tokens}/><ResultList title="Normalized-coordinate tokens" value={result.normalized_tokens}/>{result.offset_warning !== undefined && <p className="warning">{String(result.offset_warning)}</p>}<ResultList title="Scripts" value={result.scripts}/><ResultList title="Language candidates" value={result.candidates}/><ResultList title="Transformation history" value={result.transformations}/>{result.uncertain === true && <p className="warning">Uncertain: {Array.isArray(result.uncertainty_reasons) ? result.uncertainty_reasons.join("; ") : "review the result"}</p>}<label>Copyable JSON<textarea className="json" readOnly value={JSON.stringify(result, null, 2)} /></label></section>}</main>;
}

function ResultList({ title, value }: { title: string; value: unknown }) {
  if (!Array.isArray(value) || value.length === 0) return null;
  return <div><h3>{title}</h3><ul>{value.map((item, index) => <li key={index}>{JSON.stringify(item)}</li>)}</ul></div>;
}

createRoot(document.getElementById("root")!).render(<App />);
