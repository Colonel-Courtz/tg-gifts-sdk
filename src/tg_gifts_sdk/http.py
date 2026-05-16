"""Shared async HTTP base client."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Mapping
from typing import Any, cast

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
    wait_none,
)
from tenacity.wait import wait_base

from .auth import Auth
from .config import ClientConfig
from .exceptions import MarketplaceHTTPError, RetryableStatusError
from .models import Venue

_RETRYABLE_EXCEPTIONS = (httpx.TimeoutException, httpx.TransportError, RetryableStatusError)


async def _maybe_await(value: Any) -> None:
    if inspect.isawaitable(value):
        await value


class BaseAsyncMarketplaceClient:
    """Base class for async marketplace clients.

    Handles httpx client lifecycle, tenacity retries, semaphore-based concurrency limits,
    proxy config, auth mutation, and lightweight rate-limit hooks.
    """

    venue: Venue

    def __init__(
        self,
        venue: Venue,
        config: ClientConfig,
        auth: Auth | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.venue = venue
        self.config = config
        self.auth = auth
        self._transport = transport
        self._owns_client = http_client is None
        self._client = http_client or self._build_httpx_client()
        self._semaphore = asyncio.Semaphore(config.rate_limit.max_concurrency)

    def _build_httpx_client(self) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {
            "base_url": self.config.base_url,
            "timeout": self.config.timeout,
            "headers": dict(self.config.headers),
            "follow_redirects": True,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        if self.config.proxy and self._transport is None:
            signature = inspect.signature(httpx.AsyncClient.__init__)
            if "proxy" in signature.parameters:
                kwargs["proxy"] = self.config.proxy
            else:
                kwargs["proxies"] = self.config.proxy
        return httpx.AsyncClient(**kwargs)

    async def __aenter__(self) -> BaseAsyncMarketplaceClient:
        return self

    async def __aexit__(self, exc_type: object, exc: object, traceback: object) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the owned httpx client."""

        if self._owns_client:
            await self._client.aclose()

    def _wait_strategy(self) -> wait_base:
        retry = self.config.retry
        if retry.max_attempts <= 1 or (
            retry.min_wait == 0 and retry.max_wait == 0 and retry.jitter == 0
        ):
            return wait_none()
        return wait_exponential_jitter(
            initial=max(retry.min_wait, 0.001),
            max=max(retry.max_wait, retry.min_wait, 0.001),
            jitter=retry.jitter,
        )

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: Mapping[str, object] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx.Response:
        """Send an HTTP request with retries and marketplace-aware error handling."""

        retrying = AsyncRetrying(
            stop=stop_after_attempt(self.config.retry.max_attempts),
            wait=self._wait_strategy(),
            retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
            reraise=True,
        )
        async for attempt in retrying:
            with attempt:
                return await self._single_request(
                    method,
                    path,
                    params=params,
                    json=json,
                    headers=headers,
                )
        raise RuntimeError("tenacity retry loop exhausted unexpectedly")

    async def request_json(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None = None,
        json: Mapping[str, object] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        """Send a request and decode JSON."""

        response = await self.request(method, path, params=params, json=json, headers=headers)
        return response.json()

    async def _single_request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, object] | None,
        json: Mapping[str, object] | None,
        headers: Mapping[str, str] | None,
    ) -> httpx.Response:
        request = self._client.build_request(
            method,
            path,
            params=cast(Any, params),
            json=json,
            headers=headers,
        )
        if self.auth is not None:
            await self.auth.apply(request)

        before_hook = self.config.rate_limit.before_request
        after_hook = self.config.rate_limit.after_response

        async with self._semaphore:
            if before_hook is not None:
                await _maybe_await(before_hook(self.venue, request.method, str(request.url)))
            response = await self._client.send(request)
            if after_hook is not None:
                await _maybe_await(after_hook(self.venue, response.status_code, response.headers))

        if response.status_code in self.config.retry.retry_status_codes:
            text = await response.aread()
            raise RetryableStatusError(
                self.venue,
                response.status_code,
                "retryable marketplace response",
                text.decode(errors="replace"),
            )

        if response.is_error:
            text = await response.aread()
            raise MarketplaceHTTPError(
                self.venue,
                response.status_code,
                response.reason_phrase,
                text.decode(errors="replace"),
            )

        return response


__all__ = ["BaseAsyncMarketplaceClient"]
