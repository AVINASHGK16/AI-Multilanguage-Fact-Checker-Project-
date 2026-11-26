import type { Json } from "./api";

export function ProvenanceDetails({ item, assessment }: { item: Json; assessment: Json | undefined }) {
  const required = [item.document_id, item.capture_ref, item.capture_sha256, item.parent_excerpt_id, item.parent_excerpt_sha256, item.excerpt_sha256, item.coordinate_system];
  const verified = assessment?.provenance_verification === "verified" && required.every(value => typeof value === "string" && value.length > 0) && typeof item.start_char === "number" && typeof item.end_char === "number";
  const fields: Array<[string, unknown]> = [
    ["Provenance verification", assessment?.provenance_verification], ["Source document ID", item.document_id],
    ["Admission record ID", item.admission_record_id], ["Capture reference", item.capture_ref],
    ["Capture SHA-256", item.capture_sha256], ["Parent excerpt ID", item.parent_excerpt_id],
    ["Parent excerpt SHA-256", item.parent_excerpt_sha256], ["Window ID", item.passage_id],
    ["Window SHA-256", item.excerpt_sha256], ["Coordinate system", item.coordinate_system],
    ["Start / end", `${String(item.start_char ?? "—")} / ${String(item.end_char ?? "—")}`],
  ];
  return <details className="card"><summary>Evidence provenance details</summary>
    {!verified && <section className="notice warning"><b>Provenance unavailable or unverified</b><span>Do not treat this excerpt as independently verified.</span></section>}
    <dl className="metadata">{fields.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value === null || value === undefined ? "—" : String(value)}</dd></div>)}</dl>
    <p className="muted">Capture hashes identify retained content; they do not establish factual accuracy. Offsets refer to the retained excerpt, not raw HTML.</p>
  </details>;
}
