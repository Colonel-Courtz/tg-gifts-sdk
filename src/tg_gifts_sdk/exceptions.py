"""Exception hierarchy for tg-gifts-sdk."""

from __future__ import annotations

from .models import Venue


class TGGiftsSDKError(Exception):
    """Base exception for SDK-level failures."""


class AuthenticationError(TGGiftsSDKError):
    """Raised when auth configuration is invalid or rejected."""


class ParseError(TGGiftsSDKError):
    """Raised when a marketplace payload cannot be normalized."""


class MarketplaceHTTPError(TGGiftsSDKError):
    """Raised for non-retryable HTTP errors."""

    def __init__(
        self,
        venue: Venue,
        status_code: int,
        message: str,
        response_text: str | None = None,
    ) -> None:
        super().__init__(f"{venue} HTTP {status_code}: {message}")
        self.venue = venue
        self.status_code = status_code
        self.message = message
        self.response_text = response_text


class RetryableStatusError(MarketplaceHTTPError):
    """Internal marker used by the retry loop for retryable HTTP statuses."""


__all__ = [
    "AuthenticationError",
    "MarketplaceHTTPError",
    "ParseError",
    "RetryableStatusError",
    "TGGiftsSDKError",
]
