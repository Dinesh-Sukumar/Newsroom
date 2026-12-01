import asyncio
from types import SimpleNamespace

from app.connectors.website import discover_website


def test_website_connector_extracts_local_headline_and_document(monkeypatch):
    async def fake_fetch(url, headers, *, timeout, max_bytes):
        if url.endswith("/robots.txt"):
            return SimpleNamespace(status=404, body=b"")
        return SimpleNamespace(
            status=200,
            body=(
                b'<a href="/news/bengaluru-update">Bengaluru civic update</a>'
                b'<a href="/files/BBMP-tender-2026.pdf">Tender notice PDF</a>'
                b'<a href="https://outside.example/story">Outside</a>'
            ),
        )

    monkeypatch.setattr("app.connectors.website.fetch", fake_fetch)
    items, documents = asyncio.run(discover_website("https://example.gov.in", timeout_seconds=5))
    assert [item["headline"] for item in items] == ["Bengaluru civic update"]
    assert documents[0].document_type == "tender"
    assert documents[0].url.endswith("BBMP-tender-2026.pdf")
