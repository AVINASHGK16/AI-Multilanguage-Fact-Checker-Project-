# ADR 0001: Modular evidence-first boundaries

**Status:** Accepted (approved architecture)

## Decision

Organize AIML-24 around independent input understanding, claim processing, retrieval, evidence
evaluation, verification, explanation, and orchestration modules. Exchange versioned contracts
between modules. Make evidence provenance and abstention first-class concepts.

## Consequences

Experiments can replace one module without changing unrelated components. More integration work is
required to maintain contracts. This decision does not select an orchestration framework or imply
multiple autonomous agents.
