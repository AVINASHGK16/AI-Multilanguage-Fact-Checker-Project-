import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { messageForApiFailure, messageForNetworkFailure, readJsonResponse, resolveApiBaseUrl } from "./api";

describe("workbench API response handling", () => {
  it("reports non-JSON API failures clearly", async () => {
    await assert.rejects(readJsonResponse(new Response("not json", { status: 500 })), /without JSON/);
  });

  it("uses a backend error message when supplied", () => {
    const response = new Response("", { status: 503 });
    assert.equal(messageForApiFailure(response, { detail: { message: "Model is missing" } }), "Model is missing");
  });

  it("renders Pydantic validation details for an invalid request", () => {
    const response = new Response("", { status: 422 });
    assert.match(
      messageForApiFailure(response, { detail: [{ msg: "Field required" }] }),
      /Field required/,
    );
  });

  it("distinguishes an unreachable API from an HTTP response", () => {
    assert.equal(
      messageForNetworkFailure(new TypeError("Failed to fetch")),
      "The local API could not be reached. Start the backend or check the configured API address.",
    );
  });
});

describe("workbench API base URL compatibility", () => {
  it("defaults to the same-origin /api prefix", () => {
    assert.equal(resolveApiBaseUrl(undefined), "/api");
    assert.equal(resolveApiBaseUrl("  "), "/api");
    assert.equal(resolveApiBaseUrl("/api/"), "/api");
  });

  it("preserves previously supported origin-only overrides", () => {
    assert.equal(resolveApiBaseUrl("http://localhost:8000"), "http://localhost:8000/api");
    assert.equal(resolveApiBaseUrl("http://127.0.0.1:8000/"), "http://127.0.0.1:8000/api");
    assert.equal(resolveApiBaseUrl("https://api.example.com"), "https://api.example.com/api");
  });

  it("does not double-prefix explicit API bases or custom paths", () => {
    assert.equal(resolveApiBaseUrl("https://api.example.com/api/"), "https://api.example.com/api");
    assert.equal(resolveApiBaseUrl("https://api.example.com/proxy/api"), "https://api.example.com/proxy/api");
    assert.equal(resolveApiBaseUrl("/backend/api/"), "/backend/api");
  });
});
