from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings


def test_non_development_startup_blocked():
    with patch.object(settings, "environment", "production"):
        with pytest.raises(RuntimeError, match="Release blocked"):
            with TestClient(app):
                pass


def test_unlisted_cors_origin_not_permitted():
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/sources",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "access-control-allow-origin" not in response.headers


def test_development_health_remains_honest():
    with TestClient(app) as client:
        assert client.get("/api/v1/health").json()["storage"] == "in-memory-demo"
