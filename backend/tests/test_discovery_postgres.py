"""Real PostgreSQL integration; fixture sources only, no external network."""

import asyncio
from datetime import timedelta
from uuid import uuid4
from unittest.mock import AsyncMock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import sessionmaker
from app.core.config import settings
from app.database.base import Base
from app.database.models import Source, SourcePermission, RawNews, OutboxEvent, SourceFetchLog
from app.collectors import discovery
from app.api.v1 import discovery as api_module
from app.main import app


@pytest.fixture
def isolated_db(monkeypatch):
    # Isolated PostgreSQL schema; never modify live newsroom tables.
    schema = "test_" + uuid4().hex
    root = create_engine(settings.database_url)
    with root.begin() as c:
        c.exec_driver_sql('CREATE SCHEMA "' + schema + '"')
    engine = create_engine(
        settings.database_url, connect_args={"options": "-csearch_path=" + schema}
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(discovery, "SessionLocal", factory)
    monkeypatch.setattr(discovery, "engine", engine)

    def dependency():
        with factory() as db:
            yield db

    app.dependency_overrides[api_module.database] = dependency
    monkeypatch.setattr(settings, "newsroom_api_key", "test-key")
    try:
        yield factory, engine
    finally:
        app.dependency_overrides.clear()
        engine.dispose()
        with root.begin() as c:
            c.exec_driver_sql('DROP SCHEMA "' + schema + '" CASCADE')
        root.dispose()


def fixture_source(factory, approved=True):
    with factory.begin() as db:
        s = Source(
            name="TEST FIXTURE",
            source_type="rss",
            adapter="rss",
            rss_url="https://example.com/feed",
            active=True,
        )
        db.add(s)
        db.flush()
        sid = s.id
        db.add(SourcePermission(source_id=sid, status="approved" if approved else "pending_review"))
    return sid


def fixture_items():
    return (
        [
            dict(
                external_id="fixture-1",
                original_url="https://example.com/whitefield",
                canonical_url="https://example.com/whitefield",
                headline="TEST FIXTURE: Whitefield water supply",
                publisher="Controlled fixture",
                language="en",
                publication_timestamp=None,
                provider_seen_at=None,
            )
        ],
        {},
    )


def test_ingestion_is_durable_and_duplicates_emit_one_outbox(isolated_db, monkeypatch):
    factory, engine = isolated_db
    sid = fixture_source(factory)
    monkeypatch.setattr(discovery, "retrieve", AsyncMock(return_value=fixture_items()))
    assert asyncio.run(discovery.collect_one(sid))["stored"] == 1
    with factory.begin() as db:
        db.get(Source, sid).next_scheduled_at = discovery.utcnow() - timedelta(seconds=1)
    assert asyncio.run(discovery.collect_one(sid))["stored"] == 0
    engine.dispose()  # reopen connections to verify persistence independently
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(RawNews)) == 1
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 1
        r = db.scalar(select(RawNews))
        assert r.permitted_content is None
        assert r.permitted_description is None
        assert r.localities == ["Whitefield"]


def test_unapproved_sources_never_reach_network(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory, approved=False)
    retrieve = AsyncMock()
    monkeypatch.setattr(discovery, "retrieve", retrieve)
    assert asyncio.run(discovery.collect_one(sid))["status"] == "permission_denied"
    retrieve.assert_not_called()


def test_api_filters_triage_source_controls_and_auth(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)
    monkeypatch.setattr(discovery, "retrieve", AsyncMock(return_value=fixture_items()))
    asyncio.run(discovery.collect_one(sid))
    with TestClient(app) as client:
        assert client.get("/api/v1/discovery/reports").status_code == 401
        headers = {"X-Newsroom-Key": "test-key"}
        result = client.get(
            "/api/v1/discovery/reports?locality=Whitefield&q=water", headers=headers
        ).json()
        assert result["count"] == 1
        report = result["items"][0]
        assert (
            client.get("/api/v1/discovery/reports?locality=Anekal", headers=headers).json()["count"]
            == 0
        )
        assert (
            client.patch(
                "/api/v1/discovery/reports/" + report["id"] + "/review",
                headers=headers,
                json={"status": "shortlisted", "note": "Verify before publication"},
            ).status_code
            == 200
        )
        saved = client.get("/api/v1/discovery/reports?review=shortlisted", headers=headers).json()
        assert saved["items"][0]["review_note"] == "Verify before publication"
        assert (
            client.patch(
                "/api/v1/discovery/sources/" + str(sid), headers=headers, json={"enabled": False}
            ).status_code
            == 200
        )
        assert (
            client.get("/api/v1/discovery/sources", headers=headers).json()[0]["enabled"] is False
        )
        pending = client.post(
            "/api/v1/discovery/sources",
            headers=headers,
            json={"name": "TEST pending", "url": "https://example.com/feed2"},
        ).json()
        assert (
            client.patch(
                "/api/v1/discovery/sources/" + pending["id"],
                headers=headers,
                json={"enabled": True},
            ).status_code
            == 409
        )


def test_failure_persists_and_cooldown_blocks_retry(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)
    retrieve = AsyncMock(side_effect=RuntimeError("HTTP 429"))
    monkeypatch.setattr(discovery, "retrieve", retrieve)
    assert asyncio.run(discovery.collect_one(sid))["status"] == "failed"
    assert asyncio.run(discovery.collect_one(sid))["status"] == "not_due"
    assert retrieve.await_count == 1
    with factory() as db:
        s = db.get(Source, sid)
        assert s.last_error == "HTTP 429"
        assert s.consecutive_failures == 1


def test_rate_limit_message_matches_exponential_backoff(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)
    monkeypatch.setattr(
        discovery,
        "retrieve",
        AsyncMock(side_effect=RuntimeError("Provider rate limited the request (HTTP 429)")),
    )
    assert asyncio.run(discovery.collect_one(sid))["status"] == "failed"
    with factory.begin() as db:
        source = db.get(Source, sid)
        assert "30 minutes" in source.last_error
        source.next_scheduled_at = discovery.utcnow() - timedelta(seconds=1)
    assert asyncio.run(discovery.collect_one(sid))["status"] == "failed"
    with factory() as db:
        assert "60 minutes" in db.get(Source, sid).last_error


def test_concurrent_delivery_fetches_only_once(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)

    async def scenario():
        started, release = asyncio.Event(), asyncio.Event()

        async def retrieve(_source):
            started.set()
            await release.wait()
            return fixture_items()

        monkeypatch.setattr(discovery, "retrieve", retrieve)
        first = asyncio.create_task(discovery.collect_one(sid))
        await started.wait()
        assert (await discovery.collect_one(sid))["status"] == "busy"
        release.set()
        assert (await first)["stored"] == 1

    asyncio.run(scenario())
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(SourceFetchLog)) == 1
        assert db.scalar(select(func.count()).select_from(OutboxEvent)) == 1


def test_source_paused_during_fetch_cannot_store_items(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)

    async def retrieve(_source):
        with factory.begin() as db:
            db.get(Source, sid).active = False
        return fixture_items()

    monkeypatch.setattr(discovery, "retrieve", retrieve)
    assert asyncio.run(discovery.collect_one(sid))["status"] == "permission_denied"
    with factory() as db:
        assert db.scalar(select(func.count()).select_from(RawNews)) == 0


def test_cancelled_worker_records_interruption_and_releases_lock(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)
    monkeypatch.setattr(discovery, "retrieve", AsyncMock(side_effect=asyncio.CancelledError))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(discovery.collect_one(sid))
    with factory() as db:
        assert db.scalar(select(SourceFetchLog)).status == "interrupted"
        assert db.scalar(select(func.count()).select_from(RawNews)) == 0
    # A leaked session advisory lock would return busy rather than not_due.
    assert asyncio.run(discovery.collect_one(sid))["status"] == "not_due"


def test_abandoned_run_is_recovered_after_restart(isolated_db, monkeypatch):
    factory, _ = isolated_db
    sid = fixture_source(factory)
    with factory.begin() as db:
        db.get(Source, sid).next_scheduled_at = discovery.utcnow() + timedelta(minutes=30)
        run = SourceFetchLog(
            source_id=sid, status="running", started_at=discovery.utcnow() - timedelta(minutes=6)
        )
        db.add(run)
        db.flush()
        run_id = run.id
    monkeypatch.setattr(discovery, "retrieve", AsyncMock(return_value=fixture_items()))
    assert asyncio.run(discovery.collect_one(sid))["stored"] == 1
    with factory() as db:
        assert db.get(SourceFetchLog, run_id).status == "interrupted"


def test_directory_import_preserves_shared_portals_and_distinct_social_channels(
    isolated_db, monkeypatch
):
    from app.database import import_source_directory as importer
    from app.database.models import SourceDirectoryEntry, PartnerOnboardingTarget

    factory, _ = isolated_db
    monkeypatch.setattr(importer, "SessionLocal", factory)
    entries = importer.parse_directory_paragraphs(
        [
            "Government and administration",
            "001 First office\nhttps://example.com/portal",
            "002 Second office\nhttps://example.com/portal",
            "Social discovery channels",
            "116 First office\nhttps://social.example/first",
        ]
    )
    assert importer.import_entries(entries)["imported"] == 2
    assert importer.import_entries(entries)["imported"] == 0
    with factory() as db:
        rows = db.scalars(
            select(SourceDirectoryEntry).order_by(SourceDirectoryEntry.entry_number)
        ).all()
        assert len(rows) == 3
        assert rows[0].source_id == rows[1].source_id
        assert rows[2].source_id != rows[0].source_id
        assert db.scalar(select(func.sum(PartnerOnboardingTarget.requested_slots))) == 50
        assert all(not source.active for source in db.scalars(select(Source)).all())
