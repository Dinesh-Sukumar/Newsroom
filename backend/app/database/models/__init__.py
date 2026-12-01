from datetime import datetime
from uuid import UUID, uuid4
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    UniqueConstraint,
    Index,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database.base import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Source(Base):
    __tablename__ = "sources"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200))
    source_type: Mapped[str] = mapped_column(String(32), index=True)
    website_url: Mapped[str | None] = mapped_column(Text)
    rss_url: Mapped[str | None] = mapped_column(Text)
    api_endpoint: Mapped[str | None] = mapped_column(Text)
    city_id: Mapped[UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("cities.id"))
    locality_id: Mapped[UUID | None] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("localities.id")
    )
    language: Mapped[str] = mapped_column(String(8), default="en")
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=300)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    reliability: Mapped[str] = mapped_column(String(24), default="unassessed")
    secret_ref: Mapped[str | None] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15)
    next_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    health_status: Mapped[str] = mapped_column(String(24), default="unknown")
    adapter: Mapped[str] = mapped_column(String(32), default="rss")
    registry_category: Mapped[str] = mapped_column(String(64), default="general", index=True)
    configured_method: Mapped[str] = mapped_column(String(32), default="unverified")
    validation_status: Mapped[str] = mapped_column(
        String(32), default="pending_network_review", index=True
    )
    directory_reference: Mapped[str | None] = mapped_column(String(255))
    registry_source_id: Mapped[str | None] = mapped_column(String(32), unique=True)
    registry_owner: Mapped[str | None] = mapped_column(Text)
    registry_beat: Mapped[str | None] = mapped_column(Text)
    registry_coverage: Mapped[str | None] = mapped_column(Text)
    collection_method: Mapped[str | None] = mapped_column(Text)
    recommended_frequency: Mapped[str | None] = mapped_column(String(255))
    permission_class: Mapped[str | None] = mapped_column(String(16), index=True)
    reliability_tier: Mapped[str | None] = mapped_column(String(16), index=True)
    editor_assignment: Mapped[str | None] = mapped_column(Text)
    intended_usage: Mapped[str | None] = mapped_column(Text)
    sensitivity_notes: Mapped[str | None] = mapped_column(Text)
    coverage: Mapped[str] = mapped_column(String(160), default="Bengaluru Urban")
    policy_url: Mapped[str | None] = mapped_column(Text)
    permission_note: Mapped[str | None] = mapped_column(Text)
    last_error: Mapped[str | None] = mapped_column(String(500))
    etag: Mapped[str | None] = mapped_column(Text)
    last_modified: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourcePermission(Base):
    __tablename__ = "source_permissions"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(24), default="pending_review")
    full_text_storage: Mapped[bool] = mapped_column(Boolean, default=False)
    commercial_use: Mapped[bool] = mapped_column(Boolean, default=False)
    media_use: Mapped[bool] = mapped_column(Boolean, default=False)
    discovery_only: Mapped[bool] = mapped_column(Boolean, default=True)


class PartnerOnboardingTarget(Base):
    __tablename__ = "partner_onboarding_targets"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    target_type: Mapped[str] = mapped_column(String(64), unique=True)
    requested_slots: Mapped[int] = mapped_column(Integer)
    coverage: Mapped[str] = mapped_column(String(160), default="Bengaluru Urban district")
    status: Mapped[str] = mapped_column(String(32), default="prospective", index=True)
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourceDirectoryEntry(Base):
    __tablename__ = "source_directory_entries"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    directory_name: Mapped[str] = mapped_column(String(255))
    entry_number: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(64))
    coverage: Mapped[str] = mapped_column(String(160))
    source_id: Mapped[UUID | None] = mapped_column(ForeignKey("sources.id", ondelete="SET NULL"))
    match_reason: Mapped[str] = mapped_column(String(32))
    __table_args__ = (
        UniqueConstraint("directory_name", "entry_number", name="uq_directory_entry"),
    )


class City(Base):
    __tablename__ = "cities"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    country: Mapped[str] = mapped_column(String(2), default="IN")


class Locality(Base):
    __tablename__ = "localities"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    city_id: Mapped[UUID] = mapped_column(ForeignKey("cities.id"))
    name: Mapped[str] = mapped_column(String(160))
    editorial_zone: Mapped[str | None] = mapped_column(String(80))
    aliases: Mapped[dict] = mapped_column(JSONB, default=dict)


class RawNews(Base):
    __tablename__ = "raw_news"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id", name="uq_raw_source_external"),
        Index("ix_raw_collected", "collected_at"),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="RESTRICT"), index=True
    )
    external_id: Mapped[str] = mapped_column(String(1024))
    canonical_url: Mapped[str | None] = mapped_column(Text, unique=True)
    original_url: Mapped[str | None] = mapped_column(Text)
    headline: Mapped[str] = mapped_column(String(512))
    permitted_description: Mapped[str | None] = mapped_column(Text)
    permitted_content: Mapped[str | None] = mapped_column(Text)
    publication_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    language: Mapped[str] = mapped_column(String(8), default="und")
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    permission_status: Mapped[str] = mapped_column(String(24))
    processing_status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    publisher: Mapped[str] = mapped_column(String(256), default="Unknown")
    provider_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    localities: Mapped[list] = mapped_column(JSONB, default=list)
    category: Mapped[str] = mapped_column(String(64), default="general", index=True)
    review_status: Mapped[str] = mapped_column(String(32), default="unreviewed", index=True)
    review_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    event_type: Mapped[str] = mapped_column(String(120), index=True)
    aggregate_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), index=True)
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)


class SourceFetchLog(Base):
    __tablename__ = "source_fetch_logs"
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(24))
    status_code: Mapped[int | None] = mapped_column(Integer)
    discovered: Mapped[int] = mapped_column(Integer, default=0)
    stored: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SourceDocument(Base):
    """Durable tender/agenda link and optional permissioned download record."""
    __tablename__ = "source_documents"
    __table_args__ = (UniqueConstraint("source_id", "canonical_url", name="uq_source_document_url"),)
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
    source_id: Mapped[UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    canonical_url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(String(512))
    document_type: Mapped[str] = mapped_column(String(32), default="notice")
    status: Mapped[str] = mapped_column(String(24), default="discovered", index=True)
    permission_status: Mapped[str] = mapped_column(String(24), default="discovery_only")
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    storage_path: Mapped[str | None] = mapped_column(Text)
    size_bytes: Mapped[int | None] = mapped_column(Integer)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
