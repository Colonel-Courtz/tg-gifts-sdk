"""Small internal helpers."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any
from urllib.parse import quote


def format_path(template: str, **values: object) -> str:
    """Format an endpoint template with URL-encoded values."""

    encoded = {key: quote(str(value), safe="") for key, value in values.items()}
    return template.format(**encoded)


def serialize_value(value: object) -> object:
    """Return a JSON/query-safe value for common scalar inputs."""

    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, str | int | float | bool):
        return value
    return str(value)


def clean_mapping(values: Mapping[str, object]) -> dict[str, Any]:
    """Drop None values and serialize Decimals for query params or JSON payloads."""

    return {key: serialize_value(value) for key, value in values.items() if value is not None}
