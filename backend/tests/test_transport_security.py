import socket
from unittest.mock import patch
import pytest
from app.collectors.safe_http import resolve_public, fetch_sync, UnsafeURL


def dns(ip):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443))]


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://user:pass@example.com",
        "file:///etc/passwd",
        "https://example.com:8080",
        "https://example.com:invalid",
        "https://example.com/\nheader",
    ],
)
def test_unsafe_url_rejected_before_connection(url):
    with pytest.raises(UnsafeURL):
        resolve_public(url)


@pytest.mark.parametrize(
    "ip", ["127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1", "::1", "fc00::1"]
)
def test_private_dns_answers_rejected(ip):
    with patch("socket.getaddrinfo", return_value=dns(ip)), pytest.raises(UnsafeURL):
        resolve_public("https://example.com/rss")


def test_mixed_public_private_dns_rejected():
    with (
        patch("socket.getaddrinfo", return_value=dns("8.8.8.8") + dns("127.0.0.1")),
        pytest.raises(UnsafeURL),
    ):
        resolve_public("https://example.com")


def test_validated_address_is_pinned_and_query_retained():
    with patch("socket.getaddrinfo", return_value=dns("8.8.8.8")):
        assert resolve_public("https://example.com/feed?id=12") == (
            "example.com",
            "8.8.8.8",
            "/feed?id=12",
        )


def test_redirect_to_private_address_is_blocked():
    with (
        patch("socket.getaddrinfo", side_effect=[dns("8.8.8.8"), dns("127.0.0.1")]),
        patch("app.collectors.safe_http.PinnedHTTPSConnection") as connection,
    ):
        response = connection.return_value.getresponse.return_value
        response.status = 302
        response.getheaders.return_value = [("Location", "https://localhost/admin")]
        with pytest.raises(UnsafeURL):
            fetch_sync("https://example.com", {})
        assert connection.call_count == 1
        connection.return_value.close.assert_called_once()


def test_size_limit_enforced_while_reading():
    with (
        patch("socket.getaddrinfo", return_value=dns("8.8.8.8")),
        patch("app.collectors.safe_http.PinnedHTTPSConnection") as connection,
    ):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.getheaders.return_value = []
        response.read.return_value = b"123456"
        with pytest.raises(UnsafeURL):
            fetch_sync("https://example.com", {}, max_bytes=5)
        connection.return_value.close.assert_called_once()
