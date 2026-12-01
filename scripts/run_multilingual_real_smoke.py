"""Run real, local English/Hindi/Kannada pipeline smoke tests; never fake model outputs."""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from aiml24.workbench.api import create_app

PROBES = (
    (
        "english_nmmss",
        "en",
        "The National Means-cum-Merit Scholarship Scheme (NMMSS) provides "
        "an annual scholarship of ₹12,000 to eligible students.",
    ),
    (
        "hindi_vidyalaxmi",
        "hi",
        "पीएम विद्यालक्ष्मी योजना मेधावी छात्रों को वित्तीय सहायता प्रदान करती है।",
    ),
    (
        "kannada_nmmss",
        "kn",
        "NMMSS ಯೋಜನೆಯಡಿ ಅರ್ಹ ವಿದ್ಯಾರ್ಥಿಗಳಿಗೆ ವರ್ಷಕ್ಕೆ ₹12,000 ವಿದ್ಯಾರ್ಥಿವೇತನ ನೀಡಲಾಗುತ್ತದೆ.",
    ),
)

REQUIRED_PATHS = (
    "AIML24_M3_E2_CORPUS",
    "AIML24_M3_E2_CAPTURE_ROOT",
    "AIML24_E5_MODEL",
    "AIML24_M5_PROJECT",
    "AIML24_M5_CHECKPOINT",
)


def environment_ready() -> None:
    missing = [key for key in REQUIRED_PATHS if not os.getenv(key)]
    if missing:
        raise SystemExit("Required local model/corpus settings missing: " + ", ".join(missing))
    inaccessible = [key for key in REQUIRED_PATHS if not Path(os.environ[key]).exists()]
    if inaccessible:
        raise SystemExit("Configured model/corpus paths unavailable: " + ", ".join(inaccessible))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    environment_ready()
    client = TestClient(create_app())
    results = []
    failed = False
    for name, language, claim in PROBES:
        response = client.post(
            "/api/v1/claims/process",
            json={"statement": claim, "retrieval_mode": "real_source", "claim_language": language},
        )
        if response.status_code != 200:
            raise SystemExit(f"Request {name} returned HTTP {response.status_code}")
        body = response.json()
        if body["original_claim"] != claim:
            raise SystemExit("Claim changed in transit")
        passages = body["retrieved_passages"]
        invocations = body["nli_invocations"]
        admission = {row["passage_id"]: row for row in body["evidence_assessments"]}
        decisions = {row["passage_id"]: row for row in body["relevance_decisions"]}
        for call in invocations:
            pid = call["passage_id"]
            if (
                admission.get(pid, {}).get("readiness") != "eligible_for_further_evaluation"
                or admission.get(pid, {}).get("provenance_verification") != "verified"
                or decisions.get(pid, {}).get("status") != "relevant_candidate"
            ):
                failed = True
        if name == "hindi_vidyalaxmi" and any(
            "nmmss" in p["excerpt"].lower() or "nmmss" in str(p.get("title", "")).lower()
            for p in passages
            if any(call["passage_id"] == p["passage_id"] for call in invocations)
        ):
            failed = True
        if body["processing_status"] in {
            "retrieval_unavailable",
            "corpus_not_ready",
            "provider_contract_error",
            "nli_unavailable",
        }:
            failed = True
        if name == "english_nmmss" and not any(
            call["status"] == "completed"
            and call["relation"] == "entailment"
            and "pib-2323830" in call["passage_id"]
            for call in invocations
        ):
            failed = True
        results.append(
            {
                "probe": name,
                "claim_language": language,
                "original_claim": claim,
                "processing_status": body["processing_status"],
                "sources": [
                    {
                        "passage_id": p["passage_id"],
                        "publisher": p["publisher"],
                        "url": p["source_url"],
                        "evidence_language": p["language"],
                        "readiness": admission.get(p["passage_id"], {}).get("readiness"),
                        "relevance": decisions.get(p["passage_id"], {}).get("status"),
                    }
                    for p in passages
                ],
                "nli_invocations": [
                    {
                        "passage_id": call["passage_id"],
                        "status": call["status"],
                        "relation": call["relation"],
                        "scores_uncalibrated": call["scores"],
                    }
                    for call in invocations
                ],
            }
        )
    report = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "real_models_required": True,
        "passed_safety_checks": not failed,
        "probes": results,
        "limitations": [
            "This smoke test is not a human-labeled retrieval or NLI accuracy benchmark.",
            "No NLI score or entailment is a real-world factual verdict.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if failed:
        raise SystemExit("The real-model smoke detected a safety or availability regression")


if __name__ == "__main__":
    main()
