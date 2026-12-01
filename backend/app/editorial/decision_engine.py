"""Fail-closed deterministic editorial policy. AI confidence is never treated as proof."""

from dataclasses import dataclass
from enum import StrEnum


class Decision(StrEnum):
    APPROVED = "approved"
    REVIEW_REQUIRED = "review_required"
    HELD = "held"
    REJECTED = "rejected"


SENSITIVE_TERMS = {
    "crime",
    "murder",
    "assault",
    "death",
    "fatal",
    "injury",
    "communal",
    "religious",
    "political",
    "minor",
}
OFFICIAL_LOW_RISK = {"traffic", "power_supply", "water_supply", "transport", "weather"}


@dataclass(frozen=True)
class EditorialContext:
    category: str
    source_permission_approved: bool
    republication_allowed: bool
    evidence_count: int
    has_conflicting_evidence: bool = False
    citizen_report: bool = False
    sensitive: bool = False
    content_similarity: float = 0.0
    threshold: float = 0.25


@dataclass(frozen=True)
class EditorialDecision:
    status: Decision
    reasons: tuple[str, ...]


def decide(context: EditorialContext) -> EditorialDecision:
    if not context.source_permission_approved:
        return EditorialDecision(Decision.HELD, ("source_permission_not_approved",))
    if not context.republication_allowed:
        return EditorialDecision(Decision.HELD, ("republication_not_permitted",))
    if context.evidence_count <= 0:
        return EditorialDecision(Decision.HELD, ("supporting_evidence_required",))
    reasons: list[str] = []
    if context.has_conflicting_evidence:
        reasons.append("conflicting_evidence")
    if context.citizen_report:
        reasons.append("citizen_report_requires_verification")
    if context.sensitive or context.category.casefold() in SENSITIVE_TERMS:
        reasons.append("sensitive_category_requires_human_review")
    if context.content_similarity >= context.threshold:
        reasons.append("text_similarity_warning")
    if reasons:
        return EditorialDecision(Decision.REVIEW_REQUIRED, tuple(reasons))
    # All articles require human approval until an explicitly governed pilot exists.
    return EditorialDecision(Decision.REVIEW_REQUIRED, ("manual_approval_required",))
