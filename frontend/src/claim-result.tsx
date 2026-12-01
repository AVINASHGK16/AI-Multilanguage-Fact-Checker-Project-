import type { Json } from "./api";

const UNAVAILABLE = "Analysis temporarily unavailable. Please try again.";
const MORE = "More verified evidence needed";
type FriendlyResult = { label: string; summary: string; passages: Json[] };

function objects(value: unknown): Json[] {
  return Array.isArray(value) ? value.filter((item): item is Json => !!item && typeof item === "object" && !Array.isArray(item)) : [];
}

export function presentClaimResult(result: Json): FriendlyResult {
  const status = result.processing_status;
  const passages = objects(result.retrieved_passages);
  const assessments = objects(result.evidence_assessments);
  const decisions = objects(result.relevance_decisions);
  if (typeof result.original_claim !== "string" || typeof status !== "string" ||
      !Array.isArray(result.retrieved_passages) || !Array.isArray(result.evidence_assessments) || !Array.isArray(result.nli_invocations)) {
    return { label: "Analysis temporarily unavailable", summary: UNAVAILABLE, passages: [] };
  }
  const safePassages = passages.filter((passage) => assessments.some((assessment) =>
    assessment.passage_id === passage.passage_id && assessment.provenance_status === "admitted_verified" && assessment.provenance_verification === "verified"));
  if (status === "insufficient_relevant_evidence") return { label: MORE, summary: "There is not enough relevant evidence to compare this claim.", passages: safePassages };
  if (status === "corpus_not_ready") return { label: MORE, summary: "We don’t yet have enough approved evidence sources to analyze this claim.", passages: [] };
  if (status === "retrieval_unavailable") return { label: "Analysis temporarily unavailable", summary: "Evidence search is temporarily unavailable.", passages: [] };
  if (status === "nli_unavailable") return { label: "Analysis temporarily unavailable", summary: "The comparison step is temporarily unavailable.", passages: safePassages };
  if (status !== "nli_completed_no_verdict" && status !== "evidence_not_eligible") return { label: "Analysis temporarily unavailable", summary: UNAVAILABLE, passages: [] };
  const eligible = safePassages.filter((passage) => eligibleComparison(result, passage) !== null);
  const relations = eligible.map((passage) => eligibleComparison(result, passage)?.relation);
  const uncertainEligible = safePassages.some((passage) => assessments.some((assessment) => assessment.passage_id === passage.passage_id && assessment.readiness === "eligible_for_further_evaluation" && assessment.temporal_status === "known") && !decisions.some((decision) => decision.passage_id === passage.passage_id && decision.status === "relevant_candidate"));
  if (uncertainEligible) return { label: MORE, summary: "The relevance of some eligible evidence is uncertain, so more review is needed.", passages: safePassages };
  if (status === "nli_completed_no_verdict" && relations.length > 0) {
    const relevantPassages = safePassages.filter((passage) => decisions.some((decision) => decision.passage_id === passage.passage_id && decision.status === "relevant_candidate") && assessments.some((assessment) => assessment.passage_id === passage.passage_id && assessment.readiness === "eligible_for_further_evaluation" && assessment.temporal_status === "known"));
    if (relations.includes("entailment") && relations.includes("contradiction")) return { label: "Conflicting evidence", summary: "The experimental comparisons disagree across eligible excerpts. More review is needed; this is not a factual verdict.", passages: safePassages };
    if (relations.length !== relevantPassages.length) return { label: MORE, summary: "Some evidence comparisons are incomplete. More review is needed.", passages: safePassages };
    if (relations.every((relation) => relation === "entailment")) return { label: "Evidence suggests support", summary: "The experimental comparison suggests the eligible evidence may support the claim. This is not a factual verdict.", passages: safePassages };
    if (relations.every((relation) => relation === "contradiction")) return { label: "Evidence suggests contradiction", summary: "The experimental comparison suggests the eligible evidence may contradict the claim. This is not a factual verdict.", passages: safePassages };
    return { label: "Inconclusive evidence", summary: "The experimental comparison found neutral or mixed relationships. More review is needed; this is not a factual verdict.", passages: safePassages };
  }
  const outdated = safePassages.some((passage) => assessments.some((assessment) =>
    assessment.passage_id === passage.passage_id && assessment.temporal_status === "potentially_outdated"));
  return { label: MORE, summary: outdated && eligible.length === 0
    ? "The available source may be outdated, so it needs review before it can help assess this claim."
    : "The available evidence does not provide a clear basis for this claim. More review is needed.", passages: safePassages };
}

function eligibleComparison(result: Json, passage: Json): Json | null {
  if (result.processing_status !== "nli_completed_no_verdict" || typeof passage.passage_id !== "string") return null;
  const assessments = objects(result.evidence_assessments).filter((item) => item.passage_id === passage.passage_id);
  const decisions = objects(result.relevance_decisions).filter((item) => item.passage_id === passage.passage_id);
  const calls = objects(result.nli_invocations).filter((item) => item.passage_id === passage.passage_id);
  if (assessments.length !== 1 || decisions.length !== 1 || calls.length !== 1) return null;
  const [assessment] = assessments, [decision] = decisions, [call] = calls;
  if (assessment.provenance_status !== "admitted_verified" || assessment.provenance_verification !== "verified" ||
      assessment.readiness !== "eligible_for_further_evaluation" || assessment.temporal_status !== "known" ||
      decision.status !== "relevant_candidate" || call.status !== "completed" ||
      !["entailment", "contradiction", "neutral"].includes(String(call.relation))) return null;
  return call;
}

function safeSourceUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try { const url = new URL(value); return url.protocol === "https:" ? url.href : null; } catch { return null; }
}


export function ClaimResult({ result }: { result: Json }) {
  const display = presentClaimResult(result);
  const assessments = objects(result.evidence_assessments);
  const decisions = objects(result.relevance_decisions);
  const tone = display.label === "Evidence suggests support" ? "support"
    : display.label === "Evidence suggests contradiction" || display.label === "Conflicting evidence" ? "caution"
    : "uncertain";
  return <section className="result-stack claim-results" aria-label="Claim analysis result">
    <section className={"card result-summary result-tone-" + tone}>
      <div className="result-section-title"><div className="result-section-icon" aria-hidden="true">✦</div><h2>Evidence analysis result</h2><span className="research-only">EXPERIMENTAL</span></div>
      <div className="result-status-row"><span className={"result-badge result-badge-" + tone}>{display.label}</span><span className="result-caveat">Not a factual verdict</span></div>
      <div className="result-explanation"><strong>What the evidence tells us</strong><p>{display.summary}</p></div>
      <div className="submitted-claim"><span>YOUR CLAIM</span><p>{typeof result.original_claim === "string" ? result.original_claim : ""}</p></div>
    </section>
    {display.passages.length > 0 && <section className="card evidence-list">
      <div className="evidence-heading"><h2>Evidence &amp; source citations</h2><span>{display.passages.length} source {display.passages.length === 1 ? "passage" : "passages"}</span></div>
      <p className="evidence-intro">Exact excerpts from the admitted source corpus. A citation is not proof that the passage is relevant or current.</p>
      {display.passages.map((passage, index) => {
        const assessment = assessments.find((item) => item.passage_id === passage.passage_id);
        const decision = decisions.find((item) => item.passage_id === passage.passage_id);
        const outdated = assessment?.temporal_status === "potentially_outdated";
        const notEligible = assessment?.readiness !== "eligible_for_further_evaluation";
        const relevanceUncertain = decision?.status !== "relevant_candidate";
        const comparison = eligibleComparison(result, passage);
        const url = safeSourceUrl(passage.source_url);
        return <article className="source-card" key={typeof passage.passage_id === "string" ? passage.passage_id : index}>
          <div className="source-header"><span className="source-number">SOURCE {index + 1}</span><span className={"source-state " + (outdated || notEligible || relevanceUncertain ? "held" : "candidate")}>{outdated ? "Historical source" : notEligible ? "Review required" : relevanceUncertain ? "Relevance unconfirmed" : "Eligible for comparison"}</span></div>
          <h3>{typeof passage.title === "string" && passage.title ? passage.title : "Source excerpt"}</h3>
          <p className="source-publisher">{typeof passage.publisher === "string" ? passage.publisher : "Publisher not supplied"}</p>
          <div className="source-quote"><span aria-hidden="true">“</span><p className="excerpt">{typeof passage.excerpt === "string" ? passage.excerpt : ""}</p></div>
          {!notEligible && comparison?.status === "completed" && comparison.relation === "contradiction" && <p className="source-insight">The experimental comparison suggests this excerpt may contradict the claim. This is not a factual verdict.</p>}
          {!notEligible && comparison?.status === "completed" && comparison.relation === "entailment" && <p className="source-insight">The experimental comparison suggests this excerpt may support the claim. This is not a factual verdict.</p>}
          {!notEligible && comparison?.status === "completed" && comparison.relation === "neutral" && <p className="source-insight">The experimental comparison could not determine a clear relationship from this excerpt.</p>}
          {outdated ? <p className="notice warning source-warning">{typeof passage.temporal_notice === "string" && passage.temporal_notice.toLowerCase().includes("deadline") ? "This source contains an older deadline that was superseded. Do not use it as current guidance." : "This source is historical or may be outdated. It should not be used as current guidance without review."}</p>
            : notEligible ? <p className="notice warning source-warning">This source needs further review before it can be used to assess the claim.</p>
            : relevanceUncertain ? <p className="notice warning source-warning">This passage has not passed the topic-relevance check and was not used to establish support.</p> : null}
          <div className="source-footer"><span>Original publication</span>{url ? <a href={url} target="_blank" rel="noopener noreferrer">View source ↗</a> : <span>Source link unavailable</span>}</div>
        </article>;
      })}
    </section>}
  </section>;
}
