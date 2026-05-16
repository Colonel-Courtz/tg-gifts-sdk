"""Async Fragment marketplace client."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any

import httpx

from .auth import Auth
from .config import ClientConfig, MarketplaceEndpoints, RateLimitConfig, RetryConfig
from .http import BaseAsyncMarketplaceClient
from .models import FloorStats, Gift, Listing
from .parsers import extract_records, parse_floor_stats, parse_gift, parse_listing
from .utils import clean_mapping, format_path

FRAGMENT_BASE_URL = "https://fragment.com"
FRAGMENT_ENDPOINTS = MarketplaceEndpoints(
    listings="/api/collectibles/gifts",
    floor_stats="/api/collectibles/gifts/floor",
    gift_detail="/gift/{gift_id}",
)


class FragmentClient(BaseAsyncMarketplaceClient):
    """Async client for Fragment collectible gift listings.

    Fragment may expose more HTML-driven public surfaces than JSON endpoints. This class
    keeps the async SDK interface stable while endpoint adapters are verified.
    """

    def __init__(
        self,
        auth: Auth | None = None,
        *,
        base_url: str = FRAGMENT_BASE_URL,
        proxy: str | None = None,
        endpoints: MarketplaceEndpoints = FRAGMENT_ENDPOINTS,
        retry_config: RetryConfig | None = None,
        rate_limit_config: RateLimitConfig | None = None,
        config: ClientConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.endpoints = endpoints
        client_config = config or ClientConfig(
            base_url=base_url,
            proxy=proxy,
            retry=retry_config or RetryConfig(),
            rate_limit=rate_limit_config or RateLimitConfig(max_concurrency=2),
        )
        super().__init__("fragment", client_config, auth, transport=transport, http_client=http_client)

    async def get_listings(
        self,
        gift_name: str | None = None,
        *,
        min_price: Decimal | int | str | None = None,
        limit: int = 50,
        filters: Mapping[str, object] | None = None,
    ) -> list[Listing]:
        """Return normalized Fragment gift listings."""

        params = clean_mapping(
            {
                "gift_name": gift_name,
                "min_price": min_price,
                "limit": limit,
                **dict(filters or {}),
            }
        )
        data: Any = await self.request_json("GET", self.endpoints.listings, params=params)
        return [parse_listing("fragment", item) for item in extract_records(data)]

    async def get_floor_stats(self, gift_name: str) -> FloorStats:
        """Return floor stats for one gift name."""

        data: Any = await self.request_json(
            "GET",
            self.endpoints.floor_stats,
            params=clean_mapping({"gift_name": gift_name}),
        )
        return parse_floor_stats("fragment", gift_name, data)

    async def get_gift_detail(self, gift_id: str) -> Gift:
        """Return normalized gift details."""

        path = format_path(self.endpoints.gift_detail, gift_id=gift_id)
        data: Any = await self.request_json("GET", path)
        if isinstance(data, Mapping):
            return parse_gift("fragment", data)
        records = extract_records(data)
        return parse_gift("fragment", records[0] if records else {"id": gift_id})


__all__ = ["FRAGMENT_BASE_URL", "FRAGMENT_ENDPOINTS", "FragmentClient"]
