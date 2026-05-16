from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from tg_gifts_sdk.config import RetryConfig
from tg_gifts_sdk.tonnel import TONNEL_BASE_URL, TonnelClient


@pytest.mark.asyncio
async def test_tonnel_client_builds_verified_page_gifts_payload() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["host"] = request.url.host
        captured["path"] = request.url.path
        captured["method"] = request.method
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json=[
                {
                    "gift_id": 101,
                    "gift_name": "Plush Pepe",
                    "price": 12.5,
                    "asset": "TON",
                    "model": "Green (4.2%)",
                }
            ],
        )

    async with TonnelClient(
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
        retry_config=RetryConfig(max_attempts=1, min_wait=0, max_wait=0, jitter=0),
    ) as client:
        listings = await client.get_listings(
            "plush pepe",
            min_price="10",
            limit=3,
            filters={"page": 2, "model": "green", "sort": "price_desc"},
        )

    assert TONNEL_BASE_URL == "https://gifts2.tonnel.network"
    assert captured["host"] == "example.test"
    assert captured["path"] == "/api/pageGifts"
    assert captured["method"] == "POST"
    assert captured["body"]["limit"] == 3
    assert captured["body"]["page"] == 2
    assert captured["body"]["user_auth"] == ""
    assert json.loads(captured["body"]["sort"]) == {"price": -1, "gift_id": -1}
    filter_payload = json.loads(captured["body"]["filter"])
    assert filter_payload["gift_name"] == "Plush Pepe"
    assert filter_payload["model"] == "Green"
    assert filter_payload["price"]["$gte"] == 10.0
    assert listings[0].listing_id == "101"
    assert listings[0].gift_name == "Plush Pepe"
