import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { messageForApiFailure, readJsonResponse } from "./api";

describe("workbench API response handling", () => {
  it("reports non-JSON API failures clearly", async () => {
    await assert.rejects(readJsonResponse(new Response("not json", { status: 500 })), /without JSON/);
  });

  it("uses a backend error message when supplied", () => {
    const response = new Response("", { status: 503 });
    assert.equal(messageForApiFailure(response, { detail: { message: "Model is missing" } }), "Model is missing");
  });
});
