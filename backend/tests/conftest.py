import pytest
from app.core.config import settings


@pytest.fixture(autouse=True)
def disable_background_collection(monkeypatch):
    """Unit/API tests must never run uncontrolled live source collection."""
    monkeypatch.setattr(settings, "collection_enabled", False)
