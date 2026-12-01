import asyncio
from unittest.mock import AsyncMock, patch
import pytest
from app.collectors.safe_http import FetchResult
from app.collectors.rss.collector import RSSCollector, CollectionError, canonicalize_url
from app.editorial.decision_engine import decide, EditorialContext, Decision


def test_distinct_query_identifiers_not_collapsed():
    assert canonicalize_url("/news?id=1", "https://example.com") != canonicalize_url(
        "/news?id=2", "https://example.com"
    )


def test_conditional_response_does_not_parse_body():
    with patch("app.collectors.rss.collector.fetch", new_callable=AsyncMock) as fetch:
        fetch.return_value = FetchResult(304, {}, b"")
        result = asyncio.run(RSSCollector().collect("https://example.com", etag="v1"))
        assert result.items == ()
        assert result.etag == "v1"
        assert fetch.call_args.args[1]["If-None-Match"] == "v1"


def test_rss_parses_real_fixture_with_publisher_timestamp():
    body = b'<rss version="2.0"><channel><title>Fixture</title><item><guid>report-1</guid><title>Controlled test report</title><link>https://example.com/news?id=1</link><pubDate>Wed, 25 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>'
    with patch("app.collectors.rss.collector.fetch", new_callable=AsyncMock) as fetch:
        fetch.return_value = FetchResult(200, {}, body)
        result = asyncio.run(RSSCollector().collect("https://example.com"))
        assert result.items[0].external_id == "report-1"
        assert result.items[0].published_at.isoformat() == "2026-11-25T10:00:00+00:00"


def test_html_is_not_a_feed():
    with patch("app.collectors.rss.collector.fetch", new_callable=AsyncMock) as fetch:
        fetch.return_value = FetchResult(200, {}, b"<html>Access denied</html>")
        with pytest.raises(CollectionError):
            asyncio.run(RSSCollector().collect("https://example.com"))


@pytest.mark.parametrize("count", [-1, 0])
def test_missing_evidence_held(count):
    assert decide(EditorialContext("traffic", True, True, count)).status == Decision.HELD


@pytest.mark.parametrize("permission,republication", [(False, True), (True, False)])
def test_rights_fail_closed(permission, republication):
    assert decide(EditorialContext("traffic", permission, republication, 3)).status == Decision.HELD


def test_low_risk_still_requires_human():
    assert decide(EditorialContext("traffic", True, True, 3)).status == Decision.REVIEW_REQUIRED
