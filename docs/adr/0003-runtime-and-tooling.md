# ADR 0003: Python 3.12 and uv tooling

**Status:** Partially accepted: Python 3.12, uv, and pytest are approved; the supporting tools
listed below remain provisional.

## Decision

Target Python 3.12, use `uv` to resolve and lock dependencies, and use pytest for tests. Ruff,
mypy, and Hatchling are implemented support-tool choices, not explicitly approved technology
decisions.

## Consequences

Contributors require Python 3.12 and uv. The lockfile records exact resolved artifacts. CI uses
the same commands as local development. Tool status is tracked in
[`DECISION_LOG.md`](../../DECISION_LOG.md).
