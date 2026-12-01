import { strict as assert } from "node:assert";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ClaimResult, presentClaimResult } from "../claim-result";

const claim = "NMMSS scholarship is ₹12,000.";
const passage = { passage_id: "p1", excerpt: "NMMSS Provides an Annual Scholarship of ₹12,000 to Eligible Students", title: "Scholarship announcement", publisher: "Press Information Bureau", source_url: "https://www.pib.gov.in/example", capture_sha256: "secret-debug-hash" };
const assessment = { passage_id: "p1", provenance_status: "admitted_verified", provenance_verification: "verified", readiness: "eligible_for_further_evaluation", temporal_status: "known" };
const invocation = { passage_id: "p1", status: "completed", relation: "entailment", model_identifier: "internal-model", scores: { entailment: 0.99 } };
const result = { original_claim: claim, processing_status: "nli_completed_no_verdict", retrieved_passages: [passage], evidence_assessments: [assessment], nli_invocations: [invocation], submission_id: "private-id", blocking_reasons: ["internal details"] };

test("verified eligible entailment renders cautious evidence summary without internals", () => {
  const html = renderToStaticMarkup(createElement(ClaimResult, { result }));
  assert.match(html, /More verified evidence needed/);
  assert.match(html, /experimental comparison/);
  assert.match(html, /₹12,000/);
  assert.match(html, /View source/);
  for (const value of ["private-id", "internal-model", "secret-debug-hash", "0.99", "internal details"]) assert.ok(!html.includes(value));
});

test("unavailable statuses use the requested friendly wording", () => {
  for (const [status, expected] of [["corpus_not_ready", "enough approved evidence"], ["retrieval_unavailable", "Evidence search is temporarily unavailable"], ["nli_unavailable", "comparison step is temporarily unavailable"]]) {
    assert.ok(presentClaimResult({ ...result, processing_status: status }).summary.includes(expected));
  }
  assert.equal(presentClaimResult({ ...result, processing_status: "unexpected" }).summary, "Analysis temporarily unavailable. Please try again.");
  assert.equal(presentClaimResult({ processing_status: "nli_completed_no_verdict" }).label, "Analysis temporarily unavailable");
});

test("outdated, unverified, incomplete and conflicting evidence cannot imply support", () => {
  const outdated = { ...result, retrieved_passages: [{ ...passage, temporal_notice: "The deadline was superseded" }], evidence_assessments: [{ ...assessment, temporal_status: "potentially_outdated", readiness: "needs_review" }] };
  assert.equal(presentClaimResult(outdated).label, "More verified evidence needed");
  assert.match(renderToStaticMarkup(createElement(ClaimResult, { result: outdated })), /older deadline/);
  assert.equal(presentClaimResult({ ...result, evidence_assessments: [{ ...assessment, provenance_verification: "failed" }] }).passages.length, 0);
  assert.equal(presentClaimResult({ ...result, nli_invocations: [] }).label, "More verified evidence needed");
  assert.equal(presentClaimResult({ ...result, nli_invocations: [{ ...invocation, relation: "contradiction" }] }).label, "More verified evidence needed");
  assert.equal(presentClaimResult({ ...result, nli_invocations: [{ ...invocation, relation: "neutral" }] }).label, "More verified evidence needed");
});

test("unsafe links are not clickable", () => {
  const html = renderToStaticMarkup(createElement(ClaimResult, { result: { ...result, retrieved_passages: [{ ...passage, source_url: "javascript:alert(1)" }] } }));
  assert.ok(!html.includes("javascript:"));
});
