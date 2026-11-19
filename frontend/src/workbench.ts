import type { Json } from "./api";

export type AnalysisKind =
  | "normalize-a" | "normalize-b" | "tokenize-a" | "tokenize-b" | "script" | "fasttext";

export const MAX_ANALYSIS_CHARS = 10_000;
export const MAX_CLAIM_CHARS = 5_000;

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

/** Monotonic ids prevent a slow, older response from replacing a newer response. */
export class RequestVersion {
  private version = 0;
  next(): number { this.version += 1; return this.version; }
  isCurrent(value: number): boolean { return this.version === value; }
}
