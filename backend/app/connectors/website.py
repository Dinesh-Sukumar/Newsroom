"""Permission-aware connector for government and publisher web sites.

This connector discovers headlines and public tender/agenda links only.  It
does not copy article bodies or bypass robots.txt.  Linked documents are
returned as metadata so a separate, permission-gated worker can download them.
"""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

from app.collectors.safe_http import fetch
from app.processors.coverage import relevant
from app.processors.deduplicator import canonical_url


@dataclass(frozen=True)
class DiscoveredDocument:
    url: str
    title: str
    document_type: str


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self._href = href.strip()
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            self.links.append((self._href, " ".join("".join(self._text).split())))
            self._href = None
            self._text = []


_DOCUMENT_WORDS = ("tender", "agenda", "notice", "circular", "order", "download", "pdf", "eoi", "rfp")
_NEWS_WORDS = ("press", "release", "announcement", "news", "notification", "bulletin", "update")


def _robots_url(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/robots.txt"


async def discover_website(source_url: str, *, timeout_seconds: int = 15) -> tuple[list[dict], list[DiscoveredDocument]]:
    """Return metadata-only news candidates and public document links.

    A non-200 robots response is treated as unavailable, matching the RSS
    collector's safety behaviour.  The caller records the source failure and
    applies its normal retry/backoff policy.
    """
    parsed = urlparse(source_url)
    robots = await fetch(_robots_url(source_url), {"User-Agent": "Citydesk/1.0"}, timeout=timeout_seconds, max_bytes=512_000)
    if robots.status == 200:
        policy = RobotFileParser()
        policy.parse(robots.body.decode(errors="replace").splitlines())
        if not policy.can_fetch("Citydesk", source_url):
            raise RuntimeError("Collection blocked by provider robots policy")
    elif robots.status != 404:
        raise RuntimeError(f"Could not validate robots policy (HTTP {robots.status})")
    response = await fetch(source_url, {"User-Agent": "Citydesk/1.0"}, timeout=timeout_seconds, max_bytes=4_000_000)
    if response.status != 200:
        raise RuntimeError(f"Provider returned HTTP {response.status}")
    parser = _PageParser()
    parser.feed(response.body.decode(errors="replace"))
    items: list[dict] = []
    documents: list[DiscoveredDocument] = []
    seen: set[str] = set()
    for href, text in parser.links[:500]:
        absolute = canonical_url(urljoin(source_url, href))
        if not absolute or urlparse(absolute).netloc != parsed.netloc:
            continue
        label = text.strip() or absolute.rsplit("/", 1)[-1]
        lowered = f"{label} {absolute}".casefold()
        if any(word in lowered for word in _DOCUMENT_WORDS):
            kind = "tender" if "tender" in lowered or "rfp" in lowered or "eoi" in lowered else "agenda" if "agenda" in lowered else "notice"
            documents.append(DiscoveredDocument(absolute, label[:512], kind))
            continue
        if not any(word in lowered for word in _NEWS_WORDS) or not relevant(label) or absolute in seen:
            continue
        seen.add(absolute)
        items.append({"external_id": absolute, "original_url": absolute, "canonical_url": absolute,
                      "headline": label[:512], "publisher": parsed.netloc[:256], "language": "und",
                      "publication_timestamp": None, "provider_seen_at": None})
    return items, documents
