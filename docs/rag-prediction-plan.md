# Kannada and Hindi retrieval-augmented prediction plan

## User outcome

A reader submits a claim and sees **Supported**, **Contradicted**, or **Insufficient evidence**, alongside the decisive passage, publisher, date and source link. If eligible sources conflict, show both passages and explain the uncertainty. The current Submit and analyze action identifies language. Introduce a separate Check claim action when the evidence pipeline is ready.

## Implementation milestones

1. **Build a versioned evidence collection.** Start with official scholarship notices. Preserve the original Kannada, Hindi or English text, publisher, canonical URL, language, publication and effective dates, and document revision. Keep eligibility conditions and exceptions in the same passage as the amount. Give each passage a stable ID and offsets into its source. Keep synthetic fixtures in the test corpus.
2. **Measure retrieval before adding complexity.** Establish a BM25 baseline on the real collection. Evaluate multilingual embedding retrieval and a combination of the two rankings on the same claims. Preserve names, numbers, dates and negation. Measure recall at five against annotated decisive passages, separately for Kannada, Hindi and cross-language evidence.
3. **Connect eligible passages to inference.** Extend the existing claim-processing route (`POST /api/v1/claims/process`). Apply its provenance, integrity and temporal checks before inference. Pass evidence first and the claim second. Compare the frozen base model with the proposed LoRA adapter on identical passages. Record corpus, passage and model revisions. Tune decision thresholds on development data. Withhold a verdict when evidence is missing, weak or conflicting. Surface model and retrieval outages as service errors.
4. **Return traceable predictions.** Expose the verdict, decisive passage IDs, quoted text, URLs, dates and reasons in the response. Start with a template-based explanation tied to the selected passages. Render the claim and citations together in the browser. Test that every displayed quote matches its stored source span.
5. **Evaluate before release.** Split by event and source document to keep near-duplicate claims together. Freeze a held-out set with independently reviewed Kannada and Hindi labels. Include changed amounts, outdated notices, negation, mixed-language claims and missing evidence. Report per-language end-to-end accuracy, macro-F1, citation correctness, verdict coverage and sample counts. Count incorrect abstentions as errors. Until independent review is available, mark real-claim results provisional.

## First acceptance test

Index one official notice giving a scholarship amount. In each language, submit a claim repeating the amount, a claim specifying an incompatible amount for the same benefit and period, and a claim about an unmentioned benefit. Expect a supported verdict, a contradicted verdict and insufficient evidence, respectively. Check the cited passage and verify that removing the notice causes the system to withhold the first two verdicts.

## Measuring progress toward 80%

The separate training experiment in PR #14 reported 78.33% Kannada and 78.67% Hindi accuracy on 300 frozen evidence–claim pairs per language. End-to-end evaluation also tests whether retrieval finds the evidence. Target at least 80% in each language on independently reviewed claims. For each error, compare predictions with retrieved evidence and with the reference passage supplied. Use the difference to decide whether to improve retrieval, evidence selection or verification.
