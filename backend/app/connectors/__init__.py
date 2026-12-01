"""Source connectors used by the newsroom collection workers.

Connectors are deliberately small and stateless.  Durable scheduling, retries,
permissions and deduplication remain in :mod:`app.collectors.discovery`.
"""

from app.connectors.website import discover_website

__all__ = ["discover_website"]
