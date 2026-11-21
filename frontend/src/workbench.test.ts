import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { analysisRequest, canSubmitClaim, claimIsNonPersistent, codeMixingExplanation, FASTTEXT_SCORE_DISCLAIMER, languageAnalysisPresentation, languageLabel, RequestVersion, retrievalItems, retrievalRequest, syntheticWarning } from "./workbench";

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

describe("language-analysis presentation", () => {
  it("names Kannada, Hindi, and English model labels without changing their scores", () => {
    assert.equal(languageLabel("kn"), "Kannada");
    assert.equal(languageLabel("hi"), "Hindi");
    assert.equal(languageLabel("en"), "English");
    assert.equal(languageLabel("ta"), "Other model label: ta");
  });

  it("keeps native Kannada and Hindi examples separate from script inference", () => {
    const kannada = languageAnalysisPresentation({ dominant_language: "kn", code_mixing_status: "unknown", candidates: [{ language: "kn", score: 0.99 }], scripts: [{ script: "Knda", text: "ಕರ್ನಾಟಕ ಸರ್ಕಾರ", start_char: 0, end_char: 14 }] });
    const hindi = languageAnalysisPresentation({ dominant_language: "hi", code_mixing_status: "unknown", candidates: [{ language: "hi", score: 0.99 }], scripts: [{ script: "Deva", text: "सरकार ने", start_char: 0, end_char: 8 }] });
    assert.equal(kannada.dominantLanguage, "Kannada");
    assert.equal(hindi.dominantLanguage, "Hindi");
    assert.equal(kannada.codeMixingAssessment, "Language mixing has not been determined.");
    assert.equal(hindi.codeMixingAssessment, "Language mixing has not been determined.");
  });

  it("preserves Kannada and Latin source spans and offsets", () => {
    const raw = "ಬೆಂಗಳೂರು Metro scheme ಇಂದು ಮುಚ್ಚಿಲ್ಲ.";
    const view = languageAnalysisPresentation({
      raw_text: raw, dominant_language: "kn", code_mixing_status: "suspected", uncertain: true,
      uncertainty_reasons: ["sentence-level prediction may obscure code-mixed segments"],
      candidates: [{ language: "kn", score: 0.9948 }],
      scripts: [{ script: "Knda", text: "ಬೆಂಗಳೂರು", start_char: 0, end_char: 8 }, { script: "Latn", text: "Metro", start_char: 9, end_char: 14 }],
    });
    assert.equal(view.dominantLanguage, "Kannada");
    assert.deepEqual(view.scriptSpans, [{ script: "Knda", text: "ಬೆಂಗಳೂರು", start: 0, end: 8 }, { script: "Latn", text: "Metro", start: 9, end: 14 }]);
    assert.equal(raw.slice(view.scriptSpans[0].start!, view.scriptSpans[0].end!), view.scriptSpans[0].text);
    assert.match(view.codeMixingAssessment, /may be present but has not been confirmed/);
    assert.match(view.warnings.join(" "), /sentence-level prediction/);
  });

  it("preserves Hindi and Latin source spans and explains suspected mixing", () => {
    const view = languageAnalysisPresentation({
      dominant_language: "hi", code_mixing_status: "suspected", candidates: [{ language: "hi", score: 0.91 }],
      scripts: [{ script: "Deva", text: "सरकार", start_char: 0, end_char: 5 }, { script: "Latn", text: "scheme", start_char: 6, end_char: 12 }],
    });
    assert.equal(view.dominantLanguage, "Hindi");
    assert.match(view.warnings.join(" "), /Multiple writing systems/);
  });

  it("keeps English as a model label rather than deriving it from Latin script", () => {
    const view = languageAnalysisPresentation({ dominant_language: "en", code_mixing_status: "unknown", candidates: [{ language: "en", score: 0.98 }], scripts: [{ script: "Latn", text: "government", start_char: 0, end_char: 10 }] });
    assert.equal(view.dominantLanguage, "English");
    assert.equal(view.codeMixingAssessment, "Language mixing has not been determined.");
  });

  it("keeps a missing prediction visible as an uncertainty warning", () => {
    const view = languageAnalysisPresentation({ dominant_language: null, code_mixing_status: "unknown", candidates: [], scripts: [] });
    assert.equal(view.dominantLanguage, "No usable language label");
    assert.match(view.warnings.join(" "), /no usable language label/i);
  });

  it("distinguishes suspected, confirmed, and unknown code-mixing states", () => {
    assert.match(codeMixingExplanation("suspected"), /not been confirmed/);
    assert.match(codeMixingExplanation("confirmed"), /validated backend implementation/);
    assert.equal(codeMixingExplanation("unknown"), "Language mixing has not been determined.");
  });

  it("retains raw model scores as uncalibrated numeric values", () => {
    const view = languageAnalysisPresentation({ dominant_language: "kn", code_mixing_status: "unknown", uncertainty_threshold: 0.995, candidates: [{ language: "kn", score: 0.9948 }], scripts: [] });
    assert.equal(view.candidates[0].score, 0.9948);
    assert.match(view.warnings.join(" "), /below the experimental threshold/);
    assert.match(FASTTEXT_SCORE_DISCLAIMER, /uncalibrated ranking scores/);
  });
});
