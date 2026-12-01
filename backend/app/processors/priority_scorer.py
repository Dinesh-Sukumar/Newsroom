"""Urgency scoring is separate from factual confidence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Priority:
    level: str
    score: int
    requires_review: bool


def score(
    *,
    public_safety: int = 0,
    geographic_impact: int = 0,
    freshness: int = 0,
    source_authority: int = 0,
    evidence_quality: int = 0,
    sensitive: bool = False,
) -> Priority:
    values = (public_safety, geographic_impact, freshness, source_authority, evidence_quality)
    if any(v < 0 or v > 5 for v in values):
        raise ValueError("Priority inputs must be between 0 and 5")
    total = sum(values)
    level = (
        "breaking"
        if total >= 20
        else "important"
        if total >= 14
        else "routine"
        if total >= 7
        else "informational"
    )
    return Priority(level, total, sensitive or evidence_quality < 3)
