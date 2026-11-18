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
  return `API request failed (HTTP ${response.status}).`;
}
