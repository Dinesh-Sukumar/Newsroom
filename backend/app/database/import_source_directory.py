"""Import the candidate registry from the supplied Bengaluru source directory.

The importer deliberately registers candidates as disabled. It performs local
syntax validation only; network, robots and rights review are separate gates.
"""

from __future__ import annotations

import re
import sys
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select

from app.database.models import (
    PartnerOnboardingTarget,
    Source,
    SourcePermission,
    SourceDirectoryEntry,
)
from app.database.session import SessionLocal
from app.processors.deduplicator import canonical_url


HEADINGS = {
    "Government and administration": ("government", "website", "en", 30, 1800),
    "Police and emergency": ("emergency", "website", "en", 10, 900),
    "Utilities and infrastructure": ("utility", "website", "en", 20, 900),
    "Transportation": ("transport", "website", "en", 20, 900),
    "Weather and environment": ("weather", "website", "en", 20, 900),
    "English news publishers": ("publisher", "website", "en", 100, 1800),
    "Kannada news publishers": ("publisher", "website", "kn", 100, 1800),
    "Health and education": ("public_service", "website", "en", 80, 3600),
    "Community organisations": ("community", "website", "en", 120, 3600),
    "Social discovery channels": ("social", "social_api", "und", 80, 1800),
}

PARTNER_TARGETS = {
    "resident_welfare_associations": 15,
    "apartment_associations": 10,
    "local_reporters": 10,
    "citizen_volunteers": 5,
    "community_organisations": 5,
    "college_correspondents": 5,
}

ENTRY = re.compile(r"^(?P<number>\d{3})\s+(?P<name>.+?)\s*\n(?P<url>https?://\S+)$")


@dataclass(frozen=True)
class DirectoryEntry:
    number: int
    name: str
    url: str
    category: str
    method: str
    language: str
    priority: int
    interval: int
    coverage: str


def url_is_valid(url: str) -> bool:
    parts = urlsplit(url)
    return (
        parts.scheme in {"http", "https"}
        and bool(parts.hostname)
        and not parts.username
        and not parts.password
    )


def parse_directory_paragraphs(paragraphs: list[str]) -> list[DirectoryEntry]:
    category, method, language, priority, interval = HEADINGS["Government and administration"]
    coverage = "Bengaluru Urban district"
    locality_mode = False
    entries: list[DirectoryEntry] = []
    for raw in paragraphs:
        text = raw.strip()
        if not text:
            continue
        if text in HEADINGS:
            category, method, language, priority, interval = HEADINGS[text]
            locality_mode = False
            coverage = "Bengaluru Urban district"
            continue
        if text == "Locality RSS discovery URLs":
            category, method, language, priority, interval = (
                "locality_discovery",
                "rss",
                "en",
                150,
                3600,
            )
            locality_mode = True
            continue
        if locality_mode and text.endswith("(editorial grouping)"):
            coverage = text.removesuffix("(editorial grouping)").strip()
            continue
        match = ENTRY.match(text)
        if not match:
            continue
        name = match["name"].strip()
        url = match["url"].strip()
        if locality_mode:
            yield_category, yield_method, yield_language = "locality_discovery", "rss", "en"
            yield_priority, yield_interval = 150, 3600
            name = f"Google News locality discovery · {name}"
        else:
            yield_category, yield_method, yield_language = category, method, language
            yield_priority, yield_interval = priority, interval
        entries.append(
            DirectoryEntry(
                number=int(match["number"]),
                name=name,
                url=url,
                category=yield_category,
                method=yield_method,
                language=yield_language,
                priority=yield_priority,
                interval=yield_interval,
                coverage=coverage,
            )
        )
    return entries


def entries_from_docx(path: Path) -> list[DirectoryEntry]:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("python-docx must be installed to import a source directory") from exc
    document = Document(path)
    return parse_directory_paragraphs([paragraph.text for paragraph in document.paragraphs])


def entries_from_manifest(path: Path) -> list[DirectoryEntry]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("paragraphs"), list):
        raise RuntimeError("Source directory manifest must contain a paragraphs list")
    if not all(isinstance(paragraph, str) for paragraph in payload["paragraphs"]):
        raise RuntimeError("Source directory manifest paragraphs must be strings")
    return parse_directory_paragraphs(payload["paragraphs"])


def _name_key(value: str) -> str:
    value = value.casefold().replace("bengaluru", "").replace("bangalore", "")
    return re.sub(r"[^a-z0-9]+", "", value)


def _source_values(entry: DirectoryEntry) -> dict:
    is_google = "news.google.com/rss/search" in entry.url
    if is_google:
        permission_note = "Disabled: Google robots policy blocks automated RSS collection. Kept only as a documented candidate."
        validation_status = "robots_blocked"
    elif url_is_valid(entry.url):
        permission_note = (
            "Imported from Bengaluru_News_Source_Directory.docx. URL syntax is valid; "
            "network reachability, robots policy and commercial collection rights remain unverified."
        )
        validation_status = "syntax_valid_unchecked"
    else:
        permission_note = "Imported directory URL is malformed; source disabled pending correction."
        validation_status = "invalid_url"
    values = dict(
        name=entry.name,
        source_type="rss" if entry.method == "rss" else entry.category,
        adapter=entry.method,
        active=False,
        language=entry.language,
        coverage=entry.coverage,
        priority=entry.priority,
        poll_interval_seconds=entry.interval,
        registry_category=entry.category,
        configured_method=entry.method,
        validation_status=validation_status,
        directory_reference=f"Bengaluru source directory #{entry.number:03d}",
        permission_note=permission_note,
        policy_url=None,
    )
    if entry.method == "rss":
        values["rss_url"] = entry.url
    elif entry.method == "social_api":
        values["website_url"] = entry.url
        values["secret_ref"] = "requires_authorised_social_api"
    else:
        values["website_url"] = entry.url
    return values


def import_entries(entries: list[DirectoryEntry]) -> dict[str, int]:
    imported = duplicate = invalid = 0
    with SessionLocal.begin() as db:
        existing = list(db.scalars(select(Source)))
        by_url = {}
        by_name_domain = {}
        for source in existing:
            for value in (source.website_url, source.rss_url, source.api_endpoint):
                if value and canonical_url(value):
                    by_url.setdefault(canonical_url(value), source)
                    host = (urlsplit(value).hostname or "").lower().removeprefix("www.")
                    by_name_domain.setdefault((_name_key(source.name), host), source)
        for entry in entries:
            values = _source_values(entry)
            entry_key = canonical_url(entry.url)
            valid = bool(entry_key and url_is_valid(entry.url))
            if not valid:
                invalid += 1
            host = (urlsplit(entry.url).hostname or "").lower().removeprefix("www.")
            match = by_url.get(entry_key) if valid else None
            reason = "exact_url" if match else "unmatched"
            if not match and valid:
                match = by_name_domain.get((_name_key(entry.name), host))
                if match:
                    reason = "name_and_domain"
            if match:
                duplicate += 1
            elif valid:
                match = Source(**values)
                db.add(match)
                db.flush()
                db.add(
                    SourcePermission(
                        source_id=match.id,
                        status="pending_review",
                        discovery_only=True,
                        full_text_storage=False,
                        commercial_use=False,
                        media_use=False,
                    )
                )
                by_url[entry_key] = match
                by_name_domain[(_name_key(entry.name), host)] = match
                reason = "created"
                imported += 1
            row = db.scalar(
                select(SourceDirectoryEntry).where(
                    SourceDirectoryEntry.directory_name == "Bengaluru_News_Source_Directory",
                    SourceDirectoryEntry.entry_number == entry.number,
                )
            )
            if not row:
                row = SourceDirectoryEntry(
                    directory_name="Bengaluru_News_Source_Directory", entry_number=entry.number
                )
                db.add(row)
            row.name = entry.name
            row.url = entry.url
            row.category = entry.category
            row.coverage = entry.coverage
            row.source_id = match.id if match else None
            row.match_reason = reason if valid else "invalid_url"
        for target_type, requested_slots in PARTNER_TARGETS.items():
            if db.scalar(
                select(PartnerOnboardingTarget.id).where(
                    PartnerOnboardingTarget.target_type == target_type
                )
            ):
                continue
            db.add(
                PartnerOnboardingTarget(
                    target_type=target_type,
                    requested_slots=requested_slots,
                    status="prospective",
                    note="Directory-defined onboarding target; no organisation, URL, credential or partnership is assumed.",
                )
            )
    return {
        "imported": imported,
        "duplicates": duplicate,
        "invalid": invalid,
        "partner_slots": sum(PARTNER_TARGETS.values()),
    }


def main() -> None:
    if len(sys.argv) not in {2, 3}:
        raise SystemExit(
            "Usage: python -m app.database.import_source_directory [--manifest] <directory.docx|manifest.json>"
        )
    manifest = len(sys.argv) == 3 and sys.argv[1] == "--manifest"
    if len(sys.argv) == 3 and not manifest:
        raise SystemExit("Only --manifest is supported before the path")
    path = Path(sys.argv[-1]).resolve()
    if not path.is_file():
        raise SystemExit(f"Directory document does not exist: {path}")
    entries = entries_from_manifest(path) if manifest else entries_from_docx(path)
    result = import_entries(entries)
    print(f"Parsed {len(entries)} URL entries. {result}")


if __name__ == "__main__":
    main()
