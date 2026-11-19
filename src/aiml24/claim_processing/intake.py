"""Explicit-claim intake service with no persistence or checkability gate."""

from __future__ import annotations

from datetime import UTC, datetime

from aiml24.contracts.models import ClaimIntakeAcknowledgement


def acknowledge_explicit_claim(
    statement: str, received_at: datetime | None = None
) -> ClaimIntakeAcknowledgement:
    """Acknowledge one structurally validated explicit submission.

    This function intentionally does not classify, normalize, store, retrieve, or verify text.
    """

    return ClaimIntakeAcknowledgement(
        raw_statement=statement,
        received_at=received_at or datetime.now(UTC),
    )
