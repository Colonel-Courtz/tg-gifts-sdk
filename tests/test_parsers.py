from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from tg_gifts_sdk.parsers import extract_records, parse_floor_stats, parse_listing

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_parse_listing_shapes_from_all_marketplaces() -> None:
    cases = [
        ("tonnel", "tonnel_listings.json", "tonnel-1", Decimal("12.5"), 2),
        ("portals", "portals_listings.json", "portals-1", Decimal("11.9"), 1),
        ("fragment", "fragment_listings.json", "fragment-1", Decimal("13.2"), 2),
    ]

    for venue, fixture, listing_id, price, trait_count in cases:
        records = extract_records(load_fixture(fixture))
        assert len(records) == 1
        listing = parse_listing(venue, records[0])
        assert listing.venue == venue
        assert listing.listing_id == listing_id
        assert listing.gift_name == "Plush Pepe"
        assert listing.price_ton == price
        assert len(listing.traits) == trait_count
        assert listing.raw == records[0]


def test_parse_floor_stats_from_explicit_floor_and_listing_payloads() -> None:
    explicit = parse_floor_stats(
        "tonnel",
        "Plush Pepe",
        {"gift_name": "Plush Pepe", "floor_price": "10.25", "listed_count": "7", "volume_24h": "125.5"},
    )
    assert explicit.floor_price_ton == Decimal("10.25")
    assert explicit.listed_count == 7
    assert explicit.volume_24h_ton == Decimal("125.5")

    computed = parse_floor_stats(
        "fragment",
        "Plush Pepe",
        {
            "results": [
                {"slug": "a", "title": "Plush Pepe", "amount": {"value": "4.2"}},
                {"slug": "b", "title": "Plush Pepe", "amount": {"value": "3.7"}},
            ]
        },
    )
    assert computed.floor_price_ton == Decimal("3.7")
    assert computed.listed_count == 2
