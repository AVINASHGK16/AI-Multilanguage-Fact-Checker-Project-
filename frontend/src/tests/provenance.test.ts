import { strict as assert } from "node:assert";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { ProvenanceDetails } from "../provenance";

test("provenance display shows retained-excerpt coordinates and hashes", () => {
  const html = renderToStaticMarkup(createElement(ProvenanceDetails, { item: { document_id: "doc", capture_ref: "capture", capture_sha256: "hash", parent_excerpt_id: "parent", parent_excerpt_sha256: "parenthash", excerpt_sha256: "windowhash", start_char: 3, end_char: 9, coordinate_system: "retained_excerpt_characters" }, assessment: { provenance_verification: "verified" } }));
  assert.match(html, /retained_excerpt_characters/);
  assert.match(html, /Capture SHA-256/);
  assert.match(html, /3 \/ 9/);
  assert.match(html, /not raw HTML/);
  assert.doesNotMatch(html, /Provenance unavailable or unverified/);
});

test("missing provenance produces an explicit warning", () => {
  const html = renderToStaticMarkup(createElement(ProvenanceDetails, { item: {}, assessment: undefined }));
  assert.match(html, /Provenance unavailable or unverified/);
  const incomplete = renderToStaticMarkup(createElement(ProvenanceDetails, { item: {}, assessment: { provenance_verification: "verified" } }));
  assert.match(incomplete, /Provenance unavailable or unverified/);
});
