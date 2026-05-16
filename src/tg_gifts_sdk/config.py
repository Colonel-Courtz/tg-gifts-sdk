"""Configuration objects for marketplace clients."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field

from .models import Venue

HookReturn = Awaitable[None] | None
BeforeRequestHook = Callable[[Venue, str, str], HookReturn]
AfterResponseHook = Callable[[Venue, int, Mapping[str, str]], HookReturn]


@dataclass(frozen=True, slots=True)
class RetryConfig:
    """Retry/backoff settings for one client."""

    max_attempts: int = 3
    min_wait: float = 0.25
    max_wait: float = 3.0
    jitter: float = 0.25
    retry_status_codes: tuple[int, ...] = (403, 408, 409, 425, 429, 500, 502, 503, 504)

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")
        if self.min_wait < 0 or self.max_wait < 0 or self.jitter < 0:
            raise ValueError("wait and jitter values must be non-negative")


@dataclass(frozen=True, slots=True)
class RateLimitConfig:
    """Per-client concurrency limit plus optional telemetry/throttling hooks."""

    max_concurrency: int = 4
    before_request: BeforeRequestHook | None = None
    after_response: AfterResponseHook | None = None

    def __post_init__(self) -> None:
        if self.max_concurrency < 1:
            raise ValueError("max_concurrency must be >= 1")


@dataclass(frozen=True, slots=True)
class ClientConfig:
    """HTTP/client configuration shared by venue-specific clients."""

    base_url: str
    timeout: float = 20.0
    proxy: str | None = None
    headers: Mapping[str, str] = field(default_factory=dict)
    retry: RetryConfig = field(default_factory=RetryConfig)
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)


@dataclass(frozen=True, slots=True)
class MarketplaceEndpoints:
    """Configurable endpoint paths for one marketplace.

    Templates may contain `{gift_id}` or other placeholders. Values are URL-encoded by
    the client before formatting.
    """

    listings: str
    floor_stats: str
    gift_detail: str


__all__ = [
    "AfterResponseHook",
    "BeforeRequestHook",
    "ClientConfig",
    "MarketplaceEndpoints",
    "RateLimitConfig",
    "RetryConfig",
]
