# Retrieval evaluation: independent review protocol

No reviewed dataset exists yet. The accompanying CSV is a blank template, not a benchmark.
Use licensed, attributable source passages and record provenance and permitted use separately.
Do not use M5-E2 NLI examples as retrieval labels without independently judging relevance.

## Unit and sampling

Sample claims and full corpus candidates before examining rankings. Cover English, Hindi and
Kannada; same-language and cross-language directions; differing entities, amounts, dates,
negation and eligibility; related-but-wrong passages; and claims for which the entire bounded
corpus has no relevant passage. Record source family, document and passage IDs, publication
date and claim applicability dates. For each claim/passage, label relevance independently from
the evidence relation: relevant passages can support or contradict a claim. A mismatch can be
relevant contradiction or unrelated; require a rationale. Record no-relevant-evidence only
after reviewers inspect the complete, versioned candidate corpus. Missing corpus coverage is not
proof that no evidence exists outside it.

## Blind review and freezing

Two qualified language reviewers independently inspect claim, exact passage, provenance and
temporal context without model rankings or each other's answers. Record pseudonymous reviewer IDs,
qualifications, decisions, rationale and UTC timestamps in separate private review sheets.
Resolve disagreements with a named qualified adjudicator; unresolved items remain excluded.
The template's fields are placeholders; no populated row is a human approval by itself. Preserve
the source snapshot and review evidence under applicable rights and privacy rules.

Partition train, development and frozen test by source family before review or modeling. Keep
translations and near duplicates in the same family. Search for exact and near duplicates across
families and splits, document unresolved provenance, and exclude uncertain overlaps. Freeze the
test file and manifest (corpus version, reviewer protocol, hashes and split assignments) before
running models. Do not tune thresholds on the frozen test. Report labels and agreement by language,
direction, relation and reviewer, and adjudication counts.

## Metrics and abstention

For claims with relevant passages report Recall@k, MRR and nDCG with counts. For independently
confirmed no-relevant cases report whether any passage was returned and its rank/score separately;
do not count an empty relevance set as a successful recall. The current ranker always ranks dense
results when a corpus exists; it has no validated relevance threshold or automatic relevance
abstention. Record false returns and missed evidence, including date/amount/entity mismatch cases.
Future abstention must be developed on the development split, tested on untouched families, and
reported as coverage versus error with uncertainty; retrieval scores are not truth confidence.

## Consistency checks

`scripts/check_retrieval_annotations.py` checks schema, labels, paired reviewer identities,
adjudication, no-evidence consistency and family split leakage. It cannot establish reviewer
identity, qualifications, independence, legal rights, language quality, near-duplicate absence or
correctness. A human data steward must validate those facts and freeze the accepted set.
