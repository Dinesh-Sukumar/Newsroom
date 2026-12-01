"""Durable Celery application used by the collection worker and Beat scheduler."""

from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "bengaluru_newsroom",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.collection_tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "poll-approved-rss-sources": {
            "task": "app.workers.collection_tasks.poll_approved_sources",
            "schedule": 60.0,
            "options": {"expires": 55},
        },
        "refresh-source-health": {
            "task": "app.workers.collection_tasks.refresh_source_health",
            "schedule": 300.0,
            "options": {"expires": 290},
        },
    },
)
