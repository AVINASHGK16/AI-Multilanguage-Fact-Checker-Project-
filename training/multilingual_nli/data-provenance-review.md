# Training data provenance and licensing — 1 December 2026

## Decision: blocked

No training, including a CUDA trainer smoke, is permitted by the present code. The frozen-file gate detects known ID, source-group and normalized exact-pair collisions but does not prove that translations or paraphrases are disjoint. The trainer then stops unconditionally until independent source-family verification and dataset-rights clearance are implemented and verified. A flag, manually written family ID, or self-declared review is not a substitute.

## IndicXNLI Hindi and Kannada

The [dataset card](https://huggingface.co/datasets/Divyanshu/indicxnli) identifies machine translations of XNLI. Its UI metadata says CC0-1.0 but its licensing text says CC BY-NC 4.0 non-commercial research and attributes copyright to original holders. Treat the more restrictive stated research terms as a conservative working boundary; obtain authoritative rights clarification before use or redistribution. This is not a legal determination.

A local archive declares `Divyanshu/indicxnli` revision `8c37a70712aa1cabb03f6d1082ec374f4d6c23bb`. Its four Hindi/Kannada train/dev file SHA-256 values matched the archive manifest, but the pinned revision and publisher hashes could not be independently fetched in this session. The dataset source family mapping used by that archive is explicitly a row-position proxy and has not been independently validated against the frozen test. A scan found no normalized exact-pair overlaps across 392,702 train and 2,490 dev records in each language versus 900 frozen rows; this cannot exclude cross-language translation or paraphrase overlap.

## Candidate English source

[MultiNLI 1.0](https://cims.nyu.edu/~sbowman/multinli/) is a suitable candidate for English NLI training because it has labeled premise/hypothesis pairs and stable pair/prompt identifiers. The [dataset card](https://huggingface.co/datasets/nyu-mll/multi_nli) describes multiple source-specific licenses, including OANC and separately licensed fiction; attribution and applicable source terms must be checked per material and intended use. The MIT license on the baseline-code repository is not a blanket license for the corpus. No English corpus was downloaded, verified, converted, or approved here. The [base model card](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli) states the existing model was already trained on MNLI training and XNLI development; reusing these data cannot be presented as novel independent training or evaluation.

## Requirements to unblock

1. Establish the exact licensed source snapshots and hashes independently from official publishers, including all applicable upstream and genre terms and any transfer restrictions.
2. Establish and independently review original-example and translation-family identifiers covering every train, validation and frozen test row; show no overlap, including the unresolved Kannada alignment. Record methodology and audit evidence. Source IDs and reviewer assertions supplied by the training file alone do not establish this.
3. Freeze and hash the approved train/validation files, retain the original frozen M5-E2 fixture unchanged, run the checks and independently review false negatives and unresolved provenance. Verify applicability to both the archived preparation package and this PR's trainer.
4. Implement and test a verifiable human approval boundary replacing the unconditional block. Do not bypass it by using `--acknowledge-translated-pilot-risk`.
5. Only then, separately approve a CUDA smoke. RTX 3050 dedicated VRAM is 4 GB; smoke success remains a prerequisite for any pilot.
