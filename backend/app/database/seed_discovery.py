"""Seed audited discovery boundaries; restricted providers stay disabled."""

from urllib.parse import urlencode
from sqlalchemy import select
from app.database.session import SessionLocal
from app.database.models import Source, SourcePermission


def seed():
    gdelt = "https://api.gdeltproject.org/api/v2/doc/doc?" + urlencode(
        {
            "query": "(Bengaluru OR Bangalore OR Anekal OR Yelahanka OR Whitefield OR Bommasandra OR Jigani OR Attibele)",
            "mode": "ArtList",
            "format": "json",
            "maxrecords": 250,
            "timespan": "7d",
            "sort": "DateDesc",
        }
    )
    definitions = [
        dict(
            name="GDELT · Bengaluru district discovery",
            adapter="gdelt",
            source_type="discovery",
            api_endpoint=gdelt,
            website_url="https://www.gdeltproject.org/",
            active=True,
            language="und",
            policy_url="https://www.gdeltproject.org/about.html#termsofuse",
            permission_note="GDELT terms allow reuse of dataset metadata with attribution. Link-only discovery; no publisher body or media reuse. Publisher rights remain separate.",
            approved=True,
        ),
        dict(
            name="Google News · Bengaluru discovery",
            adapter="rss",
            source_type="rss",
            rss_url="https://news.google.com/rss/search?q=Bengaluru&hl=en-IN&gl=IN&ceid=IN:en",
            website_url="https://news.google.com",
            active=False,
            language="en",
            policy_url="https://news.google.com/robots.txt",
            permission_note="Disabled: robots policy disallows automated RSS fetching. A reachability probe returned RSS, but reachability does not grant collection permission.",
            approved=False,
        ),
        dict(
            name="PIB · Bengaluru region English",
            adapter="rss",
            source_type="government",
            rss_url="https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=20",
            website_url="https://www.pib.gov.in/",
            active=False,
            language="en",
            policy_url="https://www.pib.gov.in/ContentPage.aspx?lang=1&menuid=754",
            permission_note="Official feed endpoint verified; returned zero items. Reuse permission must be reviewed before activation.",
            approved=False,
        ),
        dict(
            name="PIB · Bengaluru region Kannada",
            adapter="rss",
            source_type="government",
            rss_url="https://www.pib.gov.in/RssMain.aspx?ModId=6&Lang=8&Regid=20",
            website_url="https://www.pib.gov.in/",
            active=False,
            language="kn",
            policy_url="https://www.pib.gov.in/ViewRss.aspx?lang=8&reg=20",
            permission_note="Official RSS listing verified. Collection and reuse review pending.",
            approved=False,
        ),
    ]
    with SessionLocal.begin() as db:
        for data in definitions:
            approved = data.pop("approved")
            if db.scalar(select(Source.id).where(Source.name == data["name"])):
                continue
            source = Source(
                **data,
                poll_interval_seconds=1800,
                priority=100,
                coverage="Bengaluru Urban district",
            )
            db.add(source)
            db.flush()
            db.add(
                SourcePermission(
                    source_id=source.id,
                    status="approved" if approved else "pending_review",
                    discovery_only=True,
                    full_text_storage=False,
                    commercial_use=False,
                    media_use=False,
                )
            )


if __name__ == "__main__":
    seed()
    print("Source boundaries seeded. No synthetic news inserted.")
