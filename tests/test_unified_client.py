from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from tg_gifts_sdk.aggregate import UnifiedClient
from tg_gifts_sdk.config import RetryConfig

FIXTURES = Path(__file__).parent / "fixtures"


def fixture_response(name: str) -> httpx.Response:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return httpx.Response(200, json=payload)


def transport_for(fixture_name: str) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "example.test"
        return fixture_response(fixture_name)

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_unified_client_aggregates_mocked_marketplace_listings() -> None:
    async with UnifiedClient(
        base_urls={
            "tonnel": "https://example.test",
            "portals": "https://example.test",
            "fragment": "https://example.test",
        },
        transports={
            "tonnel": transport_for("tonnel_listings.json"),
            "portals": transport_for("portals_listings.json"),
            "fragment": transport_for("fragment_listings.json"),
        },
        retry_config=RetryConfig(max_attempts=1, min_wait=0, max_wait=0, jitter=0),
    ) as client:
        listings = await client.get_listings("Plush Pepe")

    assert [listing.venue for listing in listings] == ["portals", "tonnel", "fragment"]
    assert [str(listing.price_ton) for listing in listings] == ["11.9", "12.5", "13.2"]


@pytest.mark.asyncio
async def test_unified_client_records_partial_marketplace_errors() -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": "temporary"})

    async with UnifiedClient(
        enabled_venues=("tonnel", "portals"),
        base_urls={"tonnel": "https://example.test", "portals": "https://example.test"},
        transports={
            "tonnel": httpx.MockTransport(failing_handler),
            "portals": transport_for("portals_listings.json"),
        },
        retry_config=RetryConfig(max_attempts=1, min_wait=0, max_wait=0, jitter=0),
    ) as client:
        listings = await client.get_listings("Plush Pepe")

    assert [listing.venue for listing in listings] == ["portals"]
    assert set(client.last_errors) == {"tonnel"}
