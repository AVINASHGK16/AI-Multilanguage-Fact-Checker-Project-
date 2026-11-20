import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { messageForApiFailure, messageForNetworkFailure, readJsonResponse } from "./api";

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
