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

Phase F1 deliberately contains contracts, fixtures, documentation, and empty module boundaries
only. It does not include models, translation, retrieval, a database, autonomous agents, or a
deployment target.

Start with [PROJECT_GUIDE.md](PROJECT_GUIDE.md) for an accessible project overview,
[DECISION_LOG.md](DECISION_LOG.md) for decision rationale, and
[IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md) for verified completed work.
