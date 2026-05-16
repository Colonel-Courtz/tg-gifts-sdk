"""Authentication helpers.

The marketplace auth schemes are intentionally lightweight and header-based in this MVP.
They are pluggable so a production integration can rotate Telegram WebApp init data,
JWTs, cookies, or API keys without changing client code.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

import httpx


class Auth(Protocol):
    """Protocol implemented by auth providers."""

    async def apply(self, request: httpx.Request) -> None:
        """Mutate an outgoing request with auth headers/cookies."""


def _apply_headers(request: httpx.Request, headers: Mapping[str, str]) -> None:
    for key, value in headers.items():
        if value:
            request.headers[key] = value


@dataclass(frozen=True, slots=True)
class HeaderAuth:
    """Generic static header auth provider."""

    headers: Mapping[str, str] = field(default_factory=dict)

    async def apply(self, request: httpx.Request) -> None:
        _apply_headers(request, self.headers)
        await asyncio.sleep(0)


@dataclass(frozen=True, slots=True)
class TonnelAuth:
    """Auth container for Tonnel.

    `init_data` is passed as `X-Telegram-Init-Data`; bearer/API key fields are optional
    escape hatches until the final public endpoint contract is confirmed.
    """

    init_data: str | None = None
    bearer_token: str | None = None
    api_key: str | None = None
    extra_headers: Mapping[str, str] = field(default_factory=dict)

    async def apply(self, request: httpx.Request) -> None:
        headers: dict[str, str] = dict(self.extra_headers)
        if self.init_data:
            headers["X-Telegram-Init-Data"] = self.init_data
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        if self.api_key:
            headers["X-API-Key"] = self.api_key
        _apply_headers(request, headers)
        await asyncio.sleep(0)


@dataclass(frozen=True, slots=True)
class PortalsAuth:
    """Auth container for Portals."""

    init_data: str | None = None
    bearer_token: str | None = None
    extra_headers: Mapping[str, str] = field(default_factory=dict)

    async def apply(self, request: httpx.Request) -> None:
        headers: dict[str, str] = dict(self.extra_headers)
        if self.init_data:
            headers["X-Telegram-Init-Data"] = self.init_data
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        _apply_headers(request, headers)
        await asyncio.sleep(0)


@dataclass(frozen=True, slots=True)
class FragmentAuth:
    """Auth container for Fragment.

    Fragment public pages may not need auth for read-only browsing; cookies/headers are
    supported for future authenticated collectible APIs.
    """

    cookie: str | None = None
    extra_headers: Mapping[str, str] = field(default_factory=dict)

    async def apply(self, request: httpx.Request) -> None:
        headers: dict[str, str] = dict(self.extra_headers)
        if self.cookie:
            headers["Cookie"] = self.cookie
        _apply_headers(request, headers)
        await asyncio.sleep(0)


__all__ = ["Auth", "FragmentAuth", "HeaderAuth", "PortalsAuth", "TonnelAuth"]
