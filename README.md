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
