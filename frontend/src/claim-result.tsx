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
  const invocations = objects(result.nli_invocations);
  const decisions = objects(result.relevance_decisions);
  if (typeof result.original_claim !== "string" || typeof status !== "string" ||
      !Array.isArray(result.retrieved_passages) || !Array.isArray(result.evidence_assessments) || !Array.isArray(result.nli_invocations)) {
    return { label: "Analysis temporarily unavailable", summary: UNAVAILABLE, passages: [] };
  }
  const safePassages = passages.filter((passage) => !decisions.some((decision) => decision.passage_id === passage.passage_id && decision.status === "identifiable_topic_mismatch") && assessments.some((assessment) =>
    assessment.passage_id === passage.passage_id && assessment.provenance_status === "admitted_verified" && assessment.provenance_verification === "verified"));
  if (status === "insufficient_relevant_evidence") return { label: MORE, summary: "There is not enough relevant evidence to compare this claim.", passages: safePassages };
  if (status === "corpus_not_ready") return { label: MORE, summary: "We don’t yet have enough approved evidence sources to analyze this claim.", passages: [] };
  if (status === "retrieval_unavailable") return { label: "Analysis temporarily unavailable", summary: "Evidence search is temporarily unavailable.", passages: [] };
  if (status === "nli_unavailable") return { label: "Analysis temporarily unavailable", summary: "The comparison step is temporarily unavailable.", passages: safePassages };
  if (status !== "nli_completed_no_verdict" && status !== "evidence_not_eligible") return { label: "Analysis temporarily unavailable", summary: UNAVAILABLE, passages: [] };
  const eligible = safePassages.filter((passage) => assessments.some((assessment) =>
    assessment.passage_id === passage.passage_id && assessment.readiness === "eligible_for_further_evaluation" && assessment.temporal_status === "known"));
  const outdated = safePassages.some((passage) => assessments.some((assessment) =>
    assessment.passage_id === passage.passage_id && assessment.temporal_status === "potentially_outdated"));
  return { label: MORE, summary: outdated && eligible.length === 0
    ? "The available source may be outdated, so it needs review before it can help assess this claim."
    : "The available evidence does not provide a clear basis for this claim. More review is needed.", passages: safePassages };
}

function safeSourceUrl(value: unknown): string | null {
  if (typeof value !== "string") return null;
  try { const url = new URL(value); return url.protocol === "https:" ? url.href : null; } catch { return null; }
}

export function ClaimResult({ result }: { result: Json }) {
  const display = presentClaimResult(result);
  const assessments = objects(result.evidence_assessments);
  return <section className="result-stack" aria-label="Claim analysis result">
    <section className="card"><div className="split"><h2>Result</h2><span className="status">{display.label}</span></div>
      <h3>Claim</h3><p className="excerpt">{typeof result.original_claim === "string" ? result.original_claim : ""}</p>
      <h3>Summary</h3><p>{display.summary}</p>
    </section>
    {display.passages.map((passage, index) => {
      const assessment = assessments.find((item) => item.passage_id === passage.passage_id);
      const outdated = assessment?.temporal_status === "potentially_outdated";
      const notEligible = assessment?.readiness !== "eligible_for_further_evaluation";
      const comparison = objects(result.nli_invocations).find((item) => item.passage_id === passage.passage_id);
      const url = safeSourceUrl(passage.source_url);
      return <article className="card" key={typeof passage.passage_id === "string" ? passage.passage_id : index}>
        <h2>Evidence excerpt</h2><p className="excerpt">{typeof passage.excerpt === "string" ? passage.excerpt : ""}</p>
        {typeof passage.title === "string" && <p><strong>{passage.title}</strong></p>}
        {typeof passage.publisher === "string" && <p>Source: {passage.publisher}</p>}
        {url && <a href={url} target="_blank" rel="noopener noreferrer">View source</a>}
        {!notEligible && comparison?.status === "completed" && comparison.relation === "contradiction" && <p>The experimental comparison suggests this excerpt may contradict the claim. This is not a factual verdict.</p>}
        {!notEligible && comparison?.status === "completed" && comparison.relation === "entailment" && <p>The experimental comparison suggests this excerpt may support the claim. This is not a factual verdict.</p>}
        {!notEligible && comparison?.status === "completed" && comparison.relation === "neutral" && <p>The experimental comparison could not determine a clear relationship from this excerpt.</p>}
        {outdated ? <p className="notice warning">{typeof passage.temporal_notice === "string" && passage.temporal_notice.toLowerCase().includes("deadline") ? "This source contains an older deadline that was superseded. Do not use it as current guidance." : "This source is historical or may be outdated. It should not be used as current guidance without review."}</p>
          : notEligible ? <p className="notice warning">This source needs further review before it can be used to assess the claim.</p> : null}
      </article>;
    })}
  </section>;
}
