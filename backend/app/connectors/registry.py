"""Connector/bot routing for source registry records."""
from __future__ import annotations


def bot_name(source) -> str:
    if source.adapter == "gdelt":
        return "gdelt_api_bot"
    if source.adapter in {"tender", "government"} or source.configured_method in {"tender", "scrape", "website"}:
        return "government_notice_bot"
    if source.adapter == "cap":
        return "cap_alert_bot"
    if source.adapter == "api":
        return "authorised_api_bot"
    return "rss_feed_bot"


CONNECTOR_BOTS = {
    "rss_feed_bot": "RSS/Atom conditional polling",
    "government_notice_bot": "permission-aware government web and document discovery",
    "cap_alert_bot": "CAP/RSS alert polling",
    "gdelt_api_bot": "GDELT API discovery",
    "authorised_api_bot": "credentialed API connector",
}
