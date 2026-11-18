# M2-A: Tokenization experiment

**Status:** Experimental; Candidate B is selected only as the workbench default, not as a production tokenizer.

## Candidates

| Candidate | Rule | Punctuation | Strength and limit |
| --- | --- | --- | --- |
| A | Split on non-whitespace sequences | Stays attached (`scheme!`) | Small transparent baseline, but cannot expose punctuation boundaries. |
| B | Python standard-library Unicode-aware pattern | Standalone `punct` tokens | Keeps Kannada/Devanagari spans, dates, amounts, and currency intact; it is still heuristic and not a linguistic tokenizer. |

No new dependency, model, dictionary, language routing, translation, or language identification is introduced. Candidate B's pattern keeps Indic Unicode blocks together because Python's general `\w` handling does not reliably include every combining sign with its base character.

## Offset policy

Every token has its text, half-open `start_char`/`end_char`, type, and an explicit coordinate text. The API tokenizes both the exact raw input and Candidate-A-normalized text. These are separate coordinate systems: it deliberately does **not** claim to map an offset from one form to the other. This makes NFC composition, NBSP conversion, and CRLF-to-LF changes inspectable without losing raw positions.

## Coverage and observed behavior

Deterministic tests cover Kannada, Hindi, English, Kannada/English mixed script, Hindi/English mixed script, negation (`ಇಲ್ಲ`, `नहीं`, `not`), dates (`2026-11-18`), numeric amounts, currency (`₹1,250`), punctuation, NFC/NBSP/CRLF, and token boundary reconstruction. The workbench displays raw-coordinate and normalized-coordinate tokens plus the explicit offset warning and copyable backend JSON.

Candidate B produces, for example, `ಯೋಜನೆ`, `ಇಲ್ಲ`, `.`, `₹1,250`, `2026-11-18`, and `नहीं` as separate structured tokens. It does not establish word boundaries for every language, perform morphology, determine language, or ensure semantic preservation.

## Decision

Use Candidate B as the **experimental workbench default** because it exposes inspectable punctuation and preserves requested number/date/currency units while Candidate A does not. Do not select it for production until a native-speaker-reviewed corpus covers Kannada/Hindi orthography, code mixing, names, abbreviations, URLs, emoji, and offset policy with downstream consumers. Candidate A remains available for comparison.

## Reproduction

Run `python -m pytest tests/unit/test_tokenization.py tests/api/test_workbench_api.py` from the project environment. The experiment is deterministic; its runtime measurement is the endpoint's sum of raw and normalized tokenization latency, shown in the workbench.
