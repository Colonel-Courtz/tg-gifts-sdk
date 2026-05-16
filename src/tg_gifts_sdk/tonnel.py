"""Async Tonnel marketplace client."""

from __future__ import annotations

import asyncio
import json as jsonlib
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, cast
from urllib.parse import urljoin

import httpx

from .auth import Auth, TonnelAuth
from .config import ClientConfig, MarketplaceEndpoints, RateLimitConfig, RetryConfig
from .exceptions import MarketplaceHTTPError, RetryableStatusError
from .http import BaseAsyncMarketplaceClient
from .models import FloorStats, Gift, Listing
from .parsers import extract_records, parse_floor_stats, parse_gift, parse_listing
from .utils import clean_mapping, format_path

try:  # curl_cffi is needed for Tonnel's Cloudflare/TLS impersonation path.
    from curl_cffi import requests as curl_requests
except ImportError:  # pragma: no cover - exercised only in minimal installs.
    curl_requests = None  # type: ignore[assignment]


TONNEL_BASE_URL = "https://gifts2.tonnel.network"
TONNEL_ORIGIN = "https://marketplace.tonnel.network"
TONNEL_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Accept": "*/*",
    "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": f"{TONNEL_ORIGIN}/",
    "Content-Type": "application/json",
    "Origin": TONNEL_ORIGIN,
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
}
TONNEL_ENDPOINTS = MarketplaceEndpoints(
    listings="/api/pageGifts",
    floor_stats="/api/filterStats",
    gift_detail="/api/gift/{gift_id}",
)
TONNEL_SORTS = {
    "price_asc": {"price": 1, "gift_id": -1},
    "price_desc": {"price": -1, "gift_id": -1},
    "latest": {"message_post_time": -1, "gift_id": -1},
    "mint_time": {"export_at": 1, "gift_id": -1},
    "rarity": {"rarity": -1, "gift_id": -1},
}


def _tonnel_title(text: str) -> str:
    """Title-case fragments the way Tonnel stores public gift metadata."""

    return " ".join((word[:1].upper() + word[1:]) if word else "" for word in text.split())


def _json_safe(value: object) -> object:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _coerce_int(value: object, default: int) -> int:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float, str)):
        return int(value)
    return default


class TonnelClient(BaseAsyncMarketplaceClient):
    """Async client for Tonnel gift marketplace data.

    Tonnel currently serves API traffic from `gifts2.tonnel.network` with
    `marketplace.tonnel.network` as browser origin. The default client uses curl_cffi
    TLS impersonation for live Tonnel calls, while tests/custom callers can still pass
    an httpx transport or client and exercise the same async surface offline.
    """

    def __init__(
        self,
        auth: Auth | None = None,
        *,
        base_url: str = TONNEL_BASE_URL,
        proxy: str | None = None,
        endpoints: MarketplaceEndpoints = TONNEL_ENDPOINTS,
        retry_config: RetryConfig | None = None,
        rate_limit_config: RateLimitConfig | None = None,
        config: ClientConfig | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        http_client: httpx.AsyncClient | None = None,
        use_browser_transport: bool = True,
    ) -> None:
        self.endpoints = endpoints
        self._use_browser_transport = use_browser_transport and transport is None and http_client is None
        client_config = config or ClientConfig(
            base_url=base_url,
            proxy=proxy,
            headers=TONNEL_HEADERS,
            retry=retry_config or RetryConfig(),
            rate_limit=rate_limit_config or RateLimitConfig(max_concurrency=2),
        )
        super().__init__("tonnel", client_config, auth, transport=transport, http_client=http_client)

    def _auth_data(self) -> str:
        if isinstance(self.auth, TonnelAuth) and self.auth.init_data:
            return self.auth.init_data
        return ""

    def _listings_payload(
        self,
        gift_name: str | None,
        *,
        min_price: Decimal | int | str | None,
        limit: int,
        filters: Mapping[str, object] | None,
    ) -> dict[str, object]:
        filter_options = dict(filters or {})
        filter_dict: dict[str, object] = {
            "price": {"$exists": True},
            "buyer": {"$exists": False},
            "asset": filter_options.pop("asset", "TON"),
            "refunded": {"$ne": True},
            "export_at": {"$exists": True},
        }
        if gift_name:
            filter_dict["gift_name"] = _tonnel_title(gift_name.strip())
        if min_price is not None:
            price_filter = dict(filter_dict["price"] if isinstance(filter_dict["price"], Mapping) else {})
            price_filter["$gte"] = _json_safe(Decimal(str(min_price)))
            filter_dict["price"] = price_filter
        for key in ("model", "backdrop", "symbol", "gift_id"):
            value = filter_options.pop(key, None)
            if value is not None:
                filter_dict[key] = _tonnel_title(str(value).strip()) if key != "gift_id" else value

        sort_value = filter_options.pop("sort", "price_asc")
        sort_payload: object = (
            TONNEL_SORTS.get(sort_value, sort_value) if isinstance(sort_value, str) else sort_value
        )

        payload: dict[str, object] = {
            "filter": jsonlib.dumps(_json_safe(filter_dict), separators=(",", ":")),
            "limit": limit,
            "page": _coerce_int(filter_options.pop("page", 1), 1),
            "sort": (
                jsonlib.dumps(_json_safe(sort_payload), separators=(",", ":"))
                if not isinstance(sort_payload, str)
                else sort_payload
            ),
            "ref": _coerce_int(filter_options.pop("ref", 0), 0),
            "price_range": filter_options.pop("price_range", 0),
            "user_auth": filter_options.pop("user_auth", self._auth_data()),
        }
        payload.update(clean_mapping(filter_options))
        return payload

    async def _tonnel_request_json(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: Mapping[str, object] | None = None,
    ) -> Any:
        if not self._use_browser_transport:
            return await self.request_json(method, path, params=params, json=json)
        if curl_requests is None:
            raise RuntimeError(
                "curl_cffi is required for live Tonnel Cloudflare/TLS impersonation; "
                "install tg-gifts-sdk with its default dependencies or pass an httpx client/transport"
            )
        return await asyncio.to_thread(self._tonnel_request_json_sync, method, path, params, json)

    def _tonnel_request_json_sync(
        self,
        method: str,
        path: str,
        params: Mapping[str, object] | None,
        json: Mapping[str, object] | None,
    ) -> Any:
        response = curl_requests.request(
            cast(Any, method),
            urljoin(f"{self.config.base_url.rstrip('/')}/", path.lstrip("/")),
            params=dict(params or {}),
            json=dict(json or {}) if json is not None else None,
            headers={**TONNEL_HEADERS, **dict(self.config.headers)},
            proxy=self.config.proxy,
            impersonate="firefox133",
            timeout=self.config.timeout,
        )
        if response.status_code in self.config.retry.retry_status_codes:
            raise RetryableStatusError(
                self.venue,
                response.status_code,
                "retryable marketplace response",
                response.text,
            )
        if response.status_code >= 400:
            raise MarketplaceHTTPError(
                self.venue,
                response.status_code,
                response.reason or "HTTP error",
                response.text,
            )
        return cast(Any, jsonlib.loads(response.text))

    async def get_listings(
        self,
        gift_name: str | None = None,
        *,
        min_price: Decimal | int | str | None = None,
        limit: int = 50,
        filters: Mapping[str, object] | None = None,
    ) -> list[Listing]:
        """Return normalized listings from Tonnel."""

        payload = self._listings_payload(
            gift_name,
            min_price=min_price,
            limit=limit,
            filters=filters,
        )
        data: Any = await self._tonnel_request_json("POST", self.endpoints.listings, json=payload)
        return [parse_listing("tonnel", item) for item in extract_records(data)]

    async def get_floor_stats(self, gift_name: str) -> FloorStats:
        """Return floor stats for one gift name."""

        if not self._auth_data():
            listings = await self.get_listings(gift_name=gift_name, limit=50)
            return parse_floor_stats("tonnel", gift_name, [listing.raw for listing in listings])

        data: Any = await self._tonnel_request_json(
            "POST",
            self.endpoints.floor_stats,
            json={"authData": self._auth_data()},
        )
        if isinstance(data, Mapping) and data.get("status") == "error":
            raise MarketplaceHTTPError("tonnel", 401, "Tonnel auth error", str(data.get("message")))
        return parse_floor_stats("tonnel", gift_name, data)

    async def get_gift_detail(self, gift_id: str) -> Gift:
        """Return normalized gift details."""

        path = format_path(self.endpoints.gift_detail, gift_id=gift_id)
        data: Any = await self._tonnel_request_json("GET", path)
        if isinstance(data, Mapping):
            return parse_gift("tonnel", data)
        records = extract_records(data)
        return parse_gift("tonnel", records[0] if records else {"id": gift_id})


__all__ = ["TONNEL_BASE_URL", "TONNEL_ENDPOINTS", "TONNEL_HEADERS", "TONNEL_ORIGIN", "TonnelClient"]
