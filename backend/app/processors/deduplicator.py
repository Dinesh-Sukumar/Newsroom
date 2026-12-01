"""Deterministic candidate matching; persistence and final merge decisions belong to DB layer."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def canonical_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlparse(url.strip())
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return None
    host = parts.hostname.lower()
    if parts.port and parts.port not in (80, 443):
        host = f"{host}:{parts.port}"
    query = urlencode(
        sorted(
            (k, v)
            for k, v in parse_qsl(parts.query)
            if not k.lower().startswith("utm_") and k.lower() not in TRACKING_KEYS
        )
    )
    return urlunparse((parts.scheme.lower(), host, parts.path.rstrip("/") or "/", "", query, ""))


def normalized_text(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE).strip()


def content_hash(headline: str, body: str = "") -> str:
    canonical = " ".join(normalized_text(headline + " " + body).split())
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class DuplicateCandidate:
    canonical_url: str | None
    external_id: str | None
    content_hash: str
    headline: str
    locality: str | None = None
    incident_date: str | None = None


@dataclass(frozen=True)
class DuplicateMatch:
    matched: bool
    reason: str | None
    similarity: float


def compare(
    candidate: DuplicateCandidate, existing: DuplicateCandidate, *, threshold: float = 0.92
) -> DuplicateMatch:
    if candidate.canonical_url and candidate.canonical_url == existing.canonical_url:
        return DuplicateMatch(True, "canonical_url", 1.0)
    if candidate.external_id and candidate.external_id == existing.external_id:
        return DuplicateMatch(True, "external_id", 1.0)
    if candidate.content_hash == existing.content_hash:
        return DuplicateMatch(True, "content_hash", 1.0)
    # Similar headlines alone must not merge unrelated events: require matching locality and date.
    context_matches = bool(
        candidate.locality
        and existing.locality
        and candidate.locality.casefold() == existing.locality.casefold()
        and candidate.incident_date
        and candidate.incident_date == existing.incident_date
    )
    score = SequenceMatcher(
        None, normalized_text(candidate.headline), normalized_text(existing.headline)
    ).ratio()
    return DuplicateMatch(
        context_matches and score >= threshold,
        "headline_context" if context_matches and score >= threshold else None,
        score,
    )
