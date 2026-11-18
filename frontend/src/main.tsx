import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Json = Record<string, unknown>;
const API = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

function App() {
  const [text, setText] = useState("ಬೆಂಗಳೂರು Metro scheme ಇಂದು ಮುಚ್ಚಿಲ್ಲ.");
  const [kind, setKind] = useState("fasttext");
  const [result, setResult] = useState<Json | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  async function submit() {
    setLoading(true); setError(null); setResult(null);
    const normalization = kind.startsWith("normalize");
    const response = await fetch(`${API}/api/experiments/${normalization ? "normalize" : "language"}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(normalization ? { text, candidate: kind.endsWith("b") ? "B" : "A", language: "kn" } : { text, experiment: kind }),
    }).catch(() => null);
    setLoading(false);
    if (!response) { setError("Cannot reach the local API. Start the FastAPI server and check VITE_API_BASE_URL."); return; }
    const body = await response.json() as Json;
    if (!response.ok) { setError(String((body.detail as Json | undefined)?.message ?? "API request failed")); setResult(body); return; }
    setResult(body);
  }
  return <main><header><p className="eyebrow">AIML-24 / DEVELOPMENT ONLY</p><h1>Multilingual Experiment Workbench</h1><p>Runs existing normalization and language-ID experiments. It does not fact-check claims.</p></header><section className="panel"><label>Input text<textarea value={text} onChange={e => setText(e.target.value)} maxLength={10000} /></label><div className="controls"><label>Experiment<select value={kind} onChange={e => setKind(e.target.value)}><option value="normalize-a">Normalization A — conservative Unicode</option><option value="normalize-b">Normalization B — Indic NLP</option><option value="script">Unicode script detection</option><option value="fasttext">fastText sentence language ID</option></select></label><button onClick={submit} disabled={loading || !text}>{loading ? "Running…" : "Run experiment"}</button></div></section>{error && <section className="error"><strong>Experiment unavailable</strong><p>{error}</p></section>}{result && <section className="results"><div className="summary"><h2>Backend result</h2><p><b>Original:</b> {String(result.raw_text ?? "")}</p>{result.processed_text !== undefined && <p><b>Processed:</b> {String(result.processed_text)}</p>}<p><b>Latency:</b> {Number(result.latency_ns ?? 0) / 1000} µs</p>{result.dominant_language !== undefined && <p><b>Dominant language:</b> {String(result.dominant_language ?? "unresolved")}</p>}</div><ResultList title="Scripts" value={result.scripts}/><ResultList title="Language candidates" value={result.candidates}/><ResultList title="Transformations" value={result.transformations}/>{result.uncertain === true && <p className="warning">Uncertain: {Array.isArray(result.uncertainty_reasons) ? result.uncertainty_reasons.join("; ") : "review the result"}</p>}<label>Copyable JSON<textarea className="json" readOnly value={JSON.stringify(result, null, 2)} /></label></section>}</main>;
}
function ResultList({title, value}:{title:string; value:unknown}) { if (!Array.isArray(value) || value.length === 0) return null; return <div><h3>{title}</h3><ul>{value.map((item, index) => <li key={index}>{JSON.stringify(item)}</li>)}</ul></div>; }
createRoot(document.getElementById("root")!).render(<App />);
