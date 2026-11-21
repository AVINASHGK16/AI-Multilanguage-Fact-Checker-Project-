import type { Json } from "./api";

export type AnalysisKind =
  | "normalize-a" | "normalize-b" | "tokenize-a" | "tokenize-b" | "script" | "fasttext";

export const MAX_ANALYSIS_CHARS = 10_000;
export const MAX_CLAIM_CHARS = 5_000;
export const FASTTEXT_SCORE_DISCLAIMER = "Raw fastText model scores are uncalibrated ranking scores, not confidence percentages or word-level language labels.";

export function analysisRequest(kind: AnalysisKind, text: string, language: "kn" | "hi"): { path: string; body: Json } {
  if (kind.startsWith("normalize")) return { path: "normalize", body: { text, candidate: kind.endsWith("b") ? "B" : "A", language } };
  if (kind.startsWith("tokenize")) return { path: "tokenize", body: { text, candidate: kind.endsWith("b") ? "B" : "A" } };
  return { path: "language", body: { text, experiment: kind } };
}

export function retrievalRequest(text: string, candidate: "A" | "B", topK: number): Json {
  return { text, candidate, top_k: topK };
}

export function canSubmitClaim(statement: string): boolean {
  return statement.length <= MAX_CLAIM_CHARS && statement.trim().length > 0;
}

export function syntheticWarning(result: Json): boolean {
  return result.corpus_id === "m3-e1-synthetic" || typeof result.limitations === "string";
}

export function claimIsNonPersistent(result: Json): boolean {
  return result.persistence === "not_persisted";
}

export function retrievalItems(result: Json): Json[] {
  return Array.isArray(result.results) ? result.results.filter((item): item is Json => typeof item === "object" && item !== null) : [];
}

export type LanguageCandidatePresentation = {
  label: string;
  language: string | null;
  score: number | null;
};

export type ScriptSpanPresentation = {
  script: string;
  text: string;
  start: number | null;
  end: number | null;
};

export type LanguageAnalysisPresentation = {
  dominantLanguage: string;
  candidates: LanguageCandidatePresentation[];
  scriptSpans: ScriptSpanPresentation[];
  codeMixingAssessment: string;
  warnings: string[];
};

/**
 * Converts an actual fastText response into display text only. It deliberately does not assign
 * individual languages to spans: Unicode scripts and sentence-level model labels are distinct.
 */
export function languageAnalysisPresentation(result: Json): LanguageAnalysisPresentation {
  const candidates = languageCandidates(result.candidates);
  const dominant = typeof result.dominant_language === "string" && result.dominant_language
    ? result.dominant_language
    : null;
  const warnings = Array.isArray(result.uncertainty_reasons)
    ? result.uncertainty_reasons.map(String)
    : [];
  const hasUsablePrediction = dominant !== null || candidates.some((candidate) => candidate.language !== null);
  if (!hasUsablePrediction) warnings.push("The model returned no usable language label.");
  const threshold = typeof result.uncertainty_threshold === "number" ? result.uncertainty_threshold : null;
  const topScore = candidates[0]?.score;
  if (threshold !== null && topScore !== null && topScore !== undefined && topScore < threshold) {
    warnings.push(`Top fastText score ${topScore.toFixed(4)} is below the experimental threshold ${threshold.toFixed(4)}.`);
  }

  const status = typeof result.code_mixing_status === "string" ? result.code_mixing_status : "unknown";
  if (status === "suspected" && !warnings.some((warning) => /script|mix/i.test(warning))) {
    warnings.push("Multiple writing systems make language mixing uncertain.");
  }

  return {
    dominantLanguage: languageLabel(dominant),
    candidates,
    scriptSpans: scriptSpans(result.scripts),
    codeMixingAssessment: codeMixingExplanation(status),
    warnings: [...new Set(warnings)],
  };
}

export function languageLabel(language: string | null): string {
  if (language === "kn") return "Kannada";
  if (language === "hi") return "Hindi";
  if (language === "en") return "English";
  if (!language) return "No usable language label";
  return `Other model label: ${language}`;
}

export function codeMixingExplanation(status: string): string {
  if (status === "suspected") {
    return "Multiple writing systems detected. Language mixing may be present but has not been confirmed.";
  }
  if (status === "confirmed") {
    return "Language mixing has been confirmed by a validated backend implementation.";
  }
  return "Language mixing has not been determined.";
}

function languageCandidates(value: unknown): LanguageCandidatePresentation[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is Json => typeof item === "object" && item !== null).map((item) => {
    const language = typeof item.language === "string" && item.language ? item.language : null;
    return {
      label: languageLabel(language),
      language,
      score: typeof item.score === "number" ? item.score : null,
    };
  });
}

function scriptSpans(value: unknown): ScriptSpanPresentation[] {
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is Json => typeof item === "object" && item !== null).map((item) => ({
    script: typeof item.script === "string" ? item.script : "Unknown script",
    text: typeof item.text === "string" ? item.text : "",
    start: typeof item.start_char === "number" ? item.start_char : null,
    end: typeof item.end_char === "number" ? item.end_char : null,
  }));
}

/** Monotonic ids prevent a slow, older response from replacing a newer response. */
export class RequestVersion {
  private version = 0;
  next(): number { this.version += 1; return this.version; }
  isCurrent(value: number): boolean { return this.version === value; }
}
