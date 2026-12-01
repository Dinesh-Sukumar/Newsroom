"""HTTPS transport with validated, pinned destination IPs and bounded downloads."""

from __future__ import annotations

import asyncio
import http.client
import ipaddress
import socket
import ssl
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit


class UnsafeURL(ValueError):
    pass


@dataclass(frozen=True)
class FetchResult:
    status: int
    headers: dict[str, str]
    body: bytes


def resolve_public(url: str) -> tuple[str, str, str]:
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError as exc:
        raise UnsafeURL("Invalid port") from exc
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username
        or parts.password
        or port not in (None, 443)
        or "\\" in url
        or any(ord(c) < 32 for c in url)
    ):
        raise UnsafeURL("Only public HTTPS URLs on port 443 are supported")
    hostname = parts.hostname.encode("idna").decode("ascii")
    addresses = {row[4][0] for row in socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)}
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise UnsafeURL("Destination resolves to a non-public address")
    target = parts.path or "/"
    if parts.query:
        target += "?" + parts.query
    return hostname, sorted(addresses)[0], target


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, hostname: str, address: str, timeout: float):
        super().__init__(hostname, port=443, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self) -> None:
        # Connect to the validated IP without a second DNS lookup. TLS still checks hostname.
        raw_socket = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw_socket, server_hostname=self.host)
        except BaseException:
            raw_socket.close()
            raise


def fetch_sync(
    url: str,
    headers: dict[str, str],
    timeout: float = 15,
    max_bytes: int = 2_000_000,
    max_redirects: int = 3,
) -> FetchResult:
    deadline = time.monotonic() + timeout
    for hop in range(max_redirects + 1):
        hostname, address, target = resolve_public(url)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Fetch deadline exceeded")
        conn = PinnedHTTPSConnection(hostname, address, remaining)
        try:
            conn.request(
                "GET",
                target,
                headers={**headers, "Accept-Encoding": "identity", "Connection": "close"},
            )
            response = conn.getresponse()
            response_headers = {key.lower(): value for key, value in response.getheaders()}
            if response.status in (301, 302, 303, 307, 308):
                location = response_headers.get("location")
                if hop == max_redirects or not location:
                    raise UnsafeURL("Invalid or excessive redirects")
                url = urljoin(url, location)
                continue
            if response_headers.get("content-encoding", "identity").lower() != "identity":
                raise UnsafeURL("Compressed responses are not accepted")
            if int(response_headers.get("content-length", "0")) > max_bytes:
                raise UnsafeURL("Response exceeds byte limit")
            body = bytearray()
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("Fetch deadline exceeded")
                if conn.sock:
                    conn.sock.settimeout(remaining)
                chunk = response.read(min(65536, max_bytes + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > max_bytes:
                    raise UnsafeURL("Response exceeds byte limit")
            return FetchResult(response.status, response_headers, bytes(body))
        finally:
            conn.close()
    raise UnsafeURL("Redirect limit exceeded")


async def fetch(
    url: str, headers: dict[str, str], timeout: float = 15, max_bytes: int = 2_000_000
) -> FetchResult:
    return await asyncio.to_thread(fetch_sync, url, headers, timeout, max_bytes)
