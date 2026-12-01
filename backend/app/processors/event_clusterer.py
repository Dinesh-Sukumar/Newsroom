"""Conservative candidate comparison; locality alone never merges events."""

from dataclasses import dataclass
from difflib import SequenceMatcher
from app.processors.deduplicator import normalized_text


@dataclass(frozen=True)
class EventKey:
    headline: str
    category: str
    locality: str | None
    incident_date: str | None


def similarity(a: EventKey, b: EventKey) -> float:
    if a.category != b.category or not a.incident_date or a.incident_date != b.incident_date:
        return 0.0
    if a.locality and b.locality and a.locality.casefold() != b.locality.casefold():
        return 0.0
    base = SequenceMatcher(None, normalized_text(a.headline), normalized_text(b.headline)).ratio()
    return min(1.0, base + (0.08 if a.locality and b.locality else 0.0))


def is_candidate_match(a: EventKey, b: EventKey, threshold: float = 0.88) -> bool:
    return similarity(a, b) >= threshold
