export type Json = Record<string, unknown>;

export async function readJsonResponse(response: Response): Promise<Json> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    throw new Error(`API returned ${response.status} without JSON.`);
  }
  try {
    return (await response.json()) as Json;
  } catch {
    throw new Error(`API returned invalid JSON (HTTP ${response.status}).`);
  }
}

export function messageForApiFailure(response: Response, body: Json): string {
  const detail = body.detail;
  if (typeof detail === "object" && detail !== null && "message" in detail) {
    return String(detail.message);
  }
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item === "object" && item !== null && "msg" in item ? String(item.msg) : ""))
      .filter(Boolean);
    if (messages.length) return `Please review the input: ${messages.join(" ")}`;
  }
  if (response.status === 409) return "This experiment has no available records for the selected request.";
  if (response.status === 422) return "The server could not validate this request.";
  if (response.status === 503) return "This local experiment is currently unavailable. Check its configured model artifact.";
  return `API request failed (HTTP ${response.status}).`;
}

export function messageForNetworkFailure(error: unknown): string {
  if (error instanceof TypeError) {
    return "The local API could not be reached. Start the backend or check the configured API address.";
  }
  return error instanceof Error ? error.message : "Unexpected API error.";
}

/** Resolve old origin-only overrides and newer explicit API prefixes without adding /api twice. */
export function resolveApiBaseUrl(configured: string | undefined): string {
  const value = (configured ?? "").trim().replace(/\/+$/, "");
  if (!value) return "/api";
  return /^https?:\/\/[^/?#]+$/i.test(value) ? `${value}/api` : value;
}

export async function postJson(
  url: string,
  body: Json,
  signal: AbortSignal,
): Promise<{ response: Response; body: Json }> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify(body),
  });
  return { response, body: await readJsonResponse(response) };
}
