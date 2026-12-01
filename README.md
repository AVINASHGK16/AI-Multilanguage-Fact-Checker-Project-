# AIML-24

Foundation for an evidence-first, modular fact-checking system. Initial language scope is
Kannada, Hindi, and English. Tamil and Telugu are future considerations, not current support.

## Development

This project targets Python 3.12 and uses [uv](https://docs.astral.sh/uv/) for reproducible
environments.

```powershell
uv sync --all-groups
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run pytest
```

Copy `.env.example` to `.env` only when local configuration is needed. Do not commit `.env`.

The local React/FastAPI workbench includes experimental fastText sentence-level language ID,
BM25 and multilingual E5 retrieval, reciprocal-rank fusion, source admission and temporal
assessment, and optional mDeBERTa evidence-level NLI. Synthetic experiments and a small,
human-reviewed PIB pilot have been demonstrated locally. None establishes fact-checking accuracy;
the application produces no truth verdict. No model is downloaded at runtime.

See [local setup and research limitations](docs/experiments/rag-6-readiness.md) for explicit model
and capture configuration. There is no database, translation, LLM or production deployment.

Start with [PROJECT_GUIDE.md](PROJECT_GUIDE.md) for an accessible project overview,
[DECISION_LOG.md](DECISION_LOG.md) for decision rationale, and
[IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md) for verified completed work.

## Multilingual NLI experiments

The claim processing API accepts an explicit optional `claim_language` value:
`"en"`, `"hi"`, `"kn"`, or `"und"`. The React claim checker includes a language
selector; the language value is forwarded to the NLI adapter without translating or
altering the original text. Absence of an explicit hint remains unknown, not automatically English.

See [the local training and evaluation guide](training/multilingual_nli/README.md) for
CUDA-only LoRA training, checksum-verified pretrained artifacts, English/Hindi/Kannada
per-language evaluation, data split safeguards and real-model smoke commands.
Only the training/evaluation **tools** are in the repository; no new LoRA adapter
or measured multilingual accuracy is being claimed. The source corpus remains
limited by the existing human-admission checks.
