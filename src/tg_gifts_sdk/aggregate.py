"""Unified multi-marketplace client."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterable, Mapping
from decimal import Decimal

import httpx

from .auth import FragmentAuth, PortalsAuth, TonnelAuth
from .config import RateLimitConfig, RetryConfig
from .fragment import FragmentClient
from .models import FloorStats, Listing, Venue
from .portals import PortalsClient
from .tonnel import TonnelClient

MarketplaceClient = TonnelClient | PortalsClient | FragmentClient


class UnifiedClient:
    """Aggregate Tonnel, Portals, and Fragment behind one async interface."""

    def __init__(
        self,
        *,
        tonnel_auth: TonnelAuth | None = None,
        portals_auth: PortalsAuth | None = None,
        fragment_auth: FragmentAuth | None = None,
        proxy: str | None = None,
        retry_config: RetryConfig | None = None,
        rate_limit_config: RateLimitConfig | None = None,
        tonnel_client: TonnelClient | None = None,
        portals_client: PortalsClient | None = None,
        fragment_client: FragmentClient | None = None,
        transports: Mapping[Venue, httpx.AsyncBaseTransport] | None = None,
        base_urls: Mapping[Venue, str] | None = None,
        enabled_venues: Iterable[Venue] = ("tonnel", "portals", "fragment"),
    ) -> None:
        enabled = set(enabled_venues)
        transports = transports or {}
        base_urls = base_urls or {}
        self.last_errors: dict[Venue, BaseException] = {}
        self._clients: dict[Venue, MarketplaceClient] = {}

        if "tonnel" in enabled:
            self._clients["tonnel"] = tonnel_client or TonnelClient(
                tonnel_auth,
                base_url=base_urls.get("tonnel", "https://gifts2.tonnel.network"),
                proxy=proxy,
                retry_config=retry_config,
                rate_limit_config=rate_limit_config,
                transport=transports.get("tonnel"),
            )
        if "portals" in enabled:
            self._clients["portals"] = portals_client or PortalsClient(
                portals_auth,
                base_url=base_urls.get("portals", "https://portals-market.com"),
                proxy=proxy,
                retry_config=retry_config,
                rate_limit_config=rate_limit_config,
                transport=transports.get("portals"),
            )
        if "fragment" in enabled:
            self._clients["fragment"] = fragment_client or FragmentClient(
                fragment_auth,
                base_url=base_urls.get("fragment", "https://fragment.com"),
                proxy=proxy,
                retry_config=retry_config,
                rate_limit_config=rate_limit_config,
                transport=transports.get("fragment"),
            )

    async def __aenter__(self) -> UnifiedClient:
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()

    @property
    def clients(self) -> Mapping[Venue, MarketplaceClient]:
        """Read-only view of configured marketplace clients."""

        return self._clients

    async def close(self) -> None:
        """Close all underlying clients."""

        await asyncio.gather(*(client.close() for client in self._clients.values()))

    def _select_clients(self, venues: Iterable[Venue] | None) -> dict[Venue, MarketplaceClient]:
        if venues is None:
            return dict(self._clients)
        return {venue: self._clients[venue] for venue in venues if venue in self._clients}

    async def get_floor_stats(
        self,
        gift_name: str,
        *,
        venues: Iterable[Venue] | None = None,
        raise_on_error: bool = False,
    ) -> dict[Venue, FloorStats]:
        """Fetch floor stats from all selected venues."""

        selected = self._select_clients(venues)
        results = await asyncio.gather(
            *(client.get_floor_stats(gift_name) for client in selected.values()),
            return_exceptions=True,
        )
        output: dict[Venue, FloorStats] = {}
        self.last_errors.clear()
        for venue, result in zip(selected, results, strict=True):
            if isinstance(result, BaseException):
                self.last_errors[venue] = result
                if raise_on_error:
                    raise result
            else:
                output[venue] = result
        return output

    async def get_listings(
        self,
        gift_name: str | None = None,
        *,
        min_price: Decimal | int | str | None = None,
        limit_per_venue: int = 50,
        venues: Iterable[Venue] | None = None,
        raise_on_error: bool = False,
    ) -> list[Listing]:
        """Fetch listings from selected venues and return them sorted by TON price."""

        selected = self._select_clients(venues)
        results = await asyncio.gather(
            *(
                client.get_listings(
                    gift_name=gift_name,
                    min_price=min_price,
                    limit=limit_per_venue,
                )
                for client in selected.values()
            ),
            return_exceptions=True,
        )
        listings: list[Listing] = []
        self.last_errors.clear()
        for venue, result in zip(selected, results, strict=True):
            if isinstance(result, BaseException):
                self.last_errors[venue] = result
                if raise_on_error:
                    raise result
            else:
                listings.extend(result)
        return sorted(listings, key=lambda item: item.price_ton)

    async def stream_listings(
        self,
        gift_name: str | None = None,
        *,
        min_price: Decimal | int | str | None = None,
        limit_per_venue: int = 50,
        venues: Iterable[Venue] | None = None,
        poll_interval: float | None = None,
        max_polls: int | None = 1,
        dedupe: bool = True,
    ) -> AsyncIterator[Listing]:
        """Yield listings from all selected venues.

        By default the stream performs one poll, which is ideal for scripts/tests. Set
        `poll_interval` and `max_polls=None` for a long-running monitor.
        """

        seen: set[tuple[Venue, str]] = set()
        polls = 0
        while True:
            listings = await self.get_listings(
                gift_name=gift_name,
                min_price=min_price,
                limit_per_venue=limit_per_venue,
                venues=venues,
            )
            for listing in listings:
                key = (listing.venue, listing.listing_id)
                if dedupe and key in seen:
                    continue
                seen.add(key)
                yield listing

            polls += 1
            if poll_interval is None or (max_polls is not None and polls >= max_polls):
                break
            await asyncio.sleep(poll_interval)


__all__ = ["UnifiedClient"]
