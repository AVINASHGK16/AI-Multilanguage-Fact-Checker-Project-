"""A narrow topic guard; shared scheme names do not establish semantic relevance."""

import re
from enum import StrEnum


class RelevanceStatus(StrEnum):
    RELEVANT_CANDIDATE = "relevant_candidate"
    IDENTIFIABLE_TOPIC_MISMATCH = "identifiable_topic_mismatch"
    RELEVANCE_UNCERTAIN = "relevance_uncertain"


_PATTERNS = {
    "nmmss": re.compile(
        r"(?<!\w)(?:nmmss|national\s+means[\s-]+cum[\s-]+merit\s+scholarship\s+scheme)(?!\w)", re.I
    ),
    "vidyalaxmi": re.compile(r"(?<!\w)(?:pm[\s-]+vidyalaxmi|पीएम\s+विद्यालक्ष्मी)(?!\w)", re.I),
}


def assess_relevance(claim: str, excerpt: str, title: str | None = None) -> RelevanceStatus:
    """Identify scheme mismatch, without comparing amounts or implying factual support."""
    claimed = {key for key, pattern in _PATTERNS.items() if pattern.search(claim)}
    evidence = {
        key for key, pattern in _PATTERNS.items() if pattern.search((title or "") + "\n" + excerpt)
    }
    if len(claimed) != 1 or len(evidence) != 1:
        return RelevanceStatus.RELEVANCE_UNCERTAIN
    if claimed <= evidence:
        return RelevanceStatus.RELEVANT_CANDIDATE
    return RelevanceStatus.IDENTIFIABLE_TOPIC_MISMATCH
