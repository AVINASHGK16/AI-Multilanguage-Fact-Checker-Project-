import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { analysisRequest, canSubmitClaim, claimIsNonPersistent, RequestVersion, retrievalItems, retrievalRequest, syntheticWarning } from "./workbench";

describe("workbench request contracts", () => {
  it("keeps Unicode text exact in Candidate B normalization payloads", () => {
    const text = "ಕರ್ನಾಟಕ  सरकार\n₹50,000";
    assert.deepEqual(analysisRequest("normalize-b", text, "kn"), { path: "normalize", body: { text, candidate: "B", language: "kn" } });
  });
  it("builds a retrieval payload without inventing a corpus mode", () => {
    assert.deepEqual(retrievalRequest("सरकारी योजना", "B", 3), { text: "सरकारी योजना", candidate: "B", top_k: 3 });
  });
  it("requires non-whitespace claim text", () => {
    assert.equal(canSubmitClaim("  \n "), false);
    assert.equal(canSubmitClaim(" ನಾನು ಹೇಳುತ್ತೇನೆ "), true);
  });
  it("marks synthetic retrieval results for the required warning", () => {
    assert.equal(syntheticWarning({ corpus_id: "m3-e1-synthetic" }), true);
    assert.equal(syntheticWarning({}), false);
  });
  it("recognizes the real intake acknowledgement contract without implying persistence", () => {
    assert.equal(claimIsNonPersistent({ persistence: "not_persisted", raw_statement: "ನನ್ನ ಹೇಳಿಕೆ" }), true);
    assert.equal(claimIsNonPersistent({ persistence: "durable" }), false);
  });
  it("handles populated and empty backend retrieval result lists", () => {
    assert.equal(retrievalItems({ results: [] }).length, 0);
    assert.deepEqual(retrievalItems({ results: [{ passage_id: "p-1", excerpt: "सटीक अंश" }] }), [{ passage_id: "p-1", excerpt: "सटीक अंश" }]);
  });
  it("rejects stale response versions", () => {
    const versions = new RequestVersion();
    const first = versions.next(); const second = versions.next();
    assert.equal(versions.isCurrent(first), false); assert.equal(versions.isCurrent(second), true);
  });
});
