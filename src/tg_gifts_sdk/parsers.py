"""Payload normalization utilities for marketplace-specific clients.

The parsers are intentionally tolerant: public marketplace payloads drift and the final
endpoint contracts still need confirmation. Unknown vendor fields remain available in
model.raw.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from .models import FloorStats, Gift, Listing, Trait, Venue

_LIST_KEYS = ("items", "listings", "gifts", "results", "nfts", "collectibles")
_CONTAINER_KEYS = ("data", "result", "response", "payload")
_PRICE_KEYS = (
    "price_ton",
    "priceTon",
    "ton_price",
    "tonPrice",
    "amount_ton",
    "amountTon",
    "price",
    "amount",
    "value",
)
_FLOOR_KEYS = (
    "floor_price_ton",
    "floorPriceTon",
    "floor_price",
    "floorPrice",
    "floor",
    "min_price",
    "minPrice",
    "price_ton",
    "priceTon",
    "price",
)
_NANO_KEYS = (
    "price_nano",
    "priceNano",
    "price_nanoton",
    "priceNanoton",
    "amount_nano",
    "amountNano",
    "amount_nanoton",
    "amountNanoton",
    "nano_price",
    "nanoPrice",
)


def _first(data: Mapping[str, Any], keys: Sequence[str]) -> Any:
    for key in keys:
        value = data.get(key)
        if value not in (None, ""):
            return value
    return None


def _as_mapping(value: Any) -> Mapping[str, Any] | None:
    if isinstance(value, Mapping):
        return value
    return None


def _stringish(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, Mapping):
        nested = _first(value, ("username", "address", "id", "name", "title", "slug"))
        return _stringish(nested)
    return str(value)


def decimal_or_none(value: Any) -> Decimal | None:
    """Convert common JSON scalar/mapping values to Decimal."""

    if value in (None, "") or isinstance(value, bool):
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, Mapping):
        nested = _first(value, ("ton", "amount", "value", "price", "floor"))
        return decimal_or_none(nested)
    if isinstance(value, int | float):
        return Decimal(str(value))
    if isinstance(value, str):
        cleaned = (
            value.replace("TON", "")
            .replace("ton", "")
            .replace("\u00a0", " ")
            .replace(",", "")
            .strip()
        )
        if not cleaned:
            return None
        try:
            return Decimal(cleaned)
        except InvalidOperation:
            return None
    return None


def _ton_from_value(value: Any, *, is_nano: bool = False) -> Decimal | None:
    amount = decimal_or_none(value)
    if amount is None:
        return None
    if is_nano:
        return amount / Decimal("1000000000")
    return amount


def ton_amount_from_mapping(data: Mapping[str, Any], keys: Sequence[str] = _PRICE_KEYS) -> Decimal | None:
    """Extract a TON amount from common price/floor field names."""

    for key in _NANO_KEYS:
        if key in data:
            amount = _ton_from_value(data[key], is_nano=True)
            if amount is not None:
                return amount

    for key in keys:
        if key in data:
            amount = _ton_from_value(data[key])
            if amount is not None:
                return amount

    for key, value in data.items():
        lowered = key.lower()
        if "nano" in lowered and ("price" in lowered or "amount" in lowered or "floor" in lowered):
            amount = _ton_from_value(value, is_nano=True)
            if amount is not None:
                return amount
    return None


def int_or_none(value: Any) -> int | None:
    if value in (None, "") or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.replace(",", "").strip())
        except ValueError:
            return None
    return None


def parse_datetime(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, int | float):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, str):
        normalized = value.strip().replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError:
            return None
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed
    return None


def extract_records(payload: Any, keys: Sequence[str] = _LIST_KEYS) -> list[Mapping[str, Any]]:
    """Find list-like result records in a nested JSON payload."""

    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, Mapping)]

    if not isinstance(payload, Mapping):
        return []

    for key in keys:
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, Mapping)]
        if isinstance(value, Mapping):
            nested = extract_records(value, keys)
            if nested:
                return nested

    for key in _CONTAINER_KEYS:
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, Mapping)]
        if isinstance(value, Mapping):
            nested = extract_records(value, keys)
            if nested:
                return nested

    return []


def parse_traits(value: Any) -> tuple[Trait, ...]:
    """Normalize attribute/trait payloads into `Trait` instances."""

    if not value:
        return ()

    traits: list[Trait] = []
    if isinstance(value, Mapping):
        iterable: list[Any] = [{"type": key, "value": trait_value} for key, trait_value in value.items()]
    elif isinstance(value, list | tuple):
        iterable = list(value)
    else:
        iterable = [value]

    for item in iterable:
        if isinstance(item, Mapping):
            trait_type = _stringish(
                _first(item, ("trait_type", "type", "name", "attribute", "key", "label"))
            )
            trait_value = _stringish(_first(item, ("value", "trait_value", "val", "title")))
            rarity = decimal_or_none(_first(item, ("rarity", "rarity_percent", "percent", "probability")))
            if trait_type and trait_value:
                traits.append(Trait(type=trait_type, value=trait_value, rarity=rarity, raw=item))
        else:
            text = _stringish(item)
            if text:
                traits.append(Trait(type="unknown", value=text, raw={"value": item}))
    return tuple(traits)


def _gift_name_from_item(item: Mapping[str, Any]) -> str:
    direct = _stringish(
        _first(
            item,
            (
                "gift_name",
                "giftName",
                "name",
                "title",
                "collection_name",
                "collectionName",
            ),
        )
    )
    if direct:
        return direct
    for key in ("gift", "collection", "metadata"):
        nested = _as_mapping(item.get(key))
        if nested:
            nested_name = _stringish(
                _first(nested, ("gift_name", "giftName", "name", "title", "collection_name"))
            )
            if nested_name:
                return nested_name
    return "unknown"


def _collection_name_from_item(item: Mapping[str, Any]) -> str | None:
    direct = _stringish(_first(item, ("collection_name", "collectionName", "collection")))
    if direct:
        return direct
    nested = _as_mapping(item.get("collection"))
    if nested:
        return _stringish(_first(nested, ("name", "title", "slug")))
    return None


def _seller_from_item(item: Mapping[str, Any]) -> str | None:
    return _stringish(_first(item, ("seller", "seller_address", "sellerAddress", "owner", "user")))


def _listing_id_from_item(venue: Venue, item: Mapping[str, Any]) -> str:
    listing_id = _stringish(
        _first(item, ("listing_id", "listingId", "id", "gift_id", "giftId", "nft_id", "token_id", "slug"))
    )
    if listing_id:
        return listing_id
    return f"{venue}:unknown:{abs(hash(repr(sorted(item.keys()))))}"


def parse_listing(venue: Venue, item: Mapping[str, Any]) -> Listing:
    """Normalize a single marketplace listing payload."""

    traits = parse_traits(_first(item, ("traits", "attributes", "properties")))
    price = ton_amount_from_mapping(item)
    if price is None:
        price = Decimal("0")

    listed_at = parse_datetime(_first(item, ("listed_at", "listedAt", "created_at", "createdAt", "date")))
    currency = _stringish(_first(item, ("currency", "price_currency", "priceCurrency"))) or "TON"
    url = _stringish(_first(item, ("url", "link", "href", "permalink")))

    return Listing(
        venue=venue,
        listing_id=_listing_id_from_item(venue, item),
        gift_name=_gift_name_from_item(item),
        price_ton=price,
        currency=currency.upper(),
        url=url,
        seller=_seller_from_item(item),
        collection_name=_collection_name_from_item(item),
        traits=traits,
        listed_at=listed_at,
        raw=item,
    )


def parse_gift(venue: Venue, item: Mapping[str, Any]) -> Gift:
    """Normalize a gift detail payload."""

    gift_id = _stringish(_first(item, ("gift_id", "giftId", "id", "nft_id", "token_id", "slug")))
    if not gift_id:
        gift_id = f"{venue}:unknown"
    return Gift(
        venue=venue,
        gift_id=gift_id,
        name=_gift_name_from_item(item),
        collection_name=_collection_name_from_item(item),
        owner=_stringish(_first(item, ("owner", "owner_address", "ownerAddress", "holder"))),
        traits=parse_traits(_first(item, ("traits", "attributes", "properties"))),
        raw=item,
    )


def parse_floor_stats(venue: Venue, gift_name: str, payload: Any) -> FloorStats:
    """Normalize floor statistics, computing a floor from listing rows if needed."""

    records = extract_records(payload)
    floor: Decimal | None = None
    listed_count: int | None = None
    volume_24h: Decimal | None = None
    raw_mapping = payload if isinstance(payload, Mapping) else {"items": payload}

    if isinstance(payload, Mapping):
        floor = ton_amount_from_mapping(payload, keys=_FLOOR_KEYS)
        listed_count = int_or_none(
            _first(
                payload,
                (
                    "listed_count",
                    "listedCount",
                    "listings_count",
                    "listingsCount",
                    "count",
                    "total",
                    "total_count",
                    "totalCount",
                ),
            )
        )
        volume_24h = ton_amount_from_mapping(
            payload,
            keys=("volume_24h_ton", "volume24hTon", "volume_24h", "volume24h", "volume"),
        )
        payload_gift_name = _stringish(_first(payload, ("gift_name", "giftName", "name", "title")))
        if payload_gift_name:
            gift_name = payload_gift_name

    if records:
        listing_prices: list[Decimal] = []
        for record in records:
            price = ton_amount_from_mapping(record)
            if price is not None:
                listing_prices.append(price)
        if floor is None and listing_prices:
            floor = min(listing_prices)
        if listed_count is None:
            listed_count = len(records)

    return FloorStats(
        venue=venue,
        gift_name=gift_name,
        floor_price_ton=floor,
        listed_count=listed_count,
        volume_24h_ton=volume_24h,
        raw=raw_mapping,
    )


__all__ = [
    "decimal_or_none",
    "extract_records",
    "int_or_none",
    "parse_datetime",
    "parse_floor_stats",
    "parse_gift",
    "parse_listing",
    "parse_traits",
    "ton_amount_from_mapping",
]
