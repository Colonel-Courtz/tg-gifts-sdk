"""Typed data models shared by all Telegram Gifts marketplace clients."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

Venue = Literal["tonnel", "portals", "fragment"]


@dataclass(frozen=True, slots=True)
class Trait:
    """A normalized gift trait/attribute."""

    type: str
    value: str
    rarity: Decimal | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable-ish dict representation."""

        return asdict(self)


@dataclass(frozen=True, slots=True)
class Listing:
    """A normalized marketplace listing.

    The `raw` field always preserves the marketplace-specific payload for advanced users.
    """

    venue: Venue
    listing_id: str
    gift_name: str
    price_ton: Decimal
    currency: str = "TON"
    url: str | None = None
    seller: str | None = None
    collection_name: str | None = None
    traits: tuple[Trait, ...] = ()
    listed_at: datetime | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)

    @property
    def price_float(self) -> float:
        """Convenience float view for dashboards; prefer `price_ton` for calculations."""

        return float(self.price_ton)

    def to_dict(self) -> dict[str, Any]:
        """Return a dict representation suitable for logging or JSON encoding adapters."""

        return asdict(self)


@dataclass(frozen=True, slots=True)
class Gift:
    """A normalized collectible gift detail."""

    venue: Venue
    gift_id: str
    name: str
    collection_name: str | None = None
    owner: str | None = None
    traits: tuple[Trait, ...] = ()
    raw: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a dict representation."""

        return asdict(self)


@dataclass(frozen=True, slots=True)
class FloorStats:
    """Normalized floor/market summary for one gift on one venue."""

    venue: Venue
    gift_name: str
    floor_price_ton: Decimal | None
    listed_count: int | None = None
    volume_24h_ton: Decimal | None = None
    currency: str = "TON"
    raw: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Return a dict representation."""

        return asdict(self)


__all__ = ["FloorStats", "Gift", "Listing", "Trait", "Venue"]
