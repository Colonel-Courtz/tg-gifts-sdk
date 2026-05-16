# tg-gifts-sdk

Local MVP artifact for TON Society grants-and-bounties issue #1229: **Unified Async Python SDK for Telegram Gifts Marketplaces**.

This repository contains an async-first Python package that normalizes Telegram Gifts marketplace data from Tonnel, Portals, and Fragment behind one interface.

> Status: bounty submission artifact. Tonnel public listings use `gifts2.tonnel.network` + `marketplace.tonnel.network` origin + `curl_cffi` Firefox TLS impersonation. Portals and Fragment adapters keep endpoint/auth configuration explicit so maintainers can wire final marketplace contracts without changing the unified async SDK surface.

## Features implemented

- Async clients using `httpx.AsyncClient` for standard endpoints, plus `curl_cffi` TLS impersonation for Tonnel's Cloudflare-protected public listing endpoint:
  - `tg_gifts_sdk.tonnel.TonnelClient`
  - `tg_gifts_sdk.portals.PortalsClient`
  - `tg_gifts_sdk.fragment.FragmentClient`
- Unified aggregator: `tg_gifts_sdk.aggregate.UnifiedClient`
- Typed dataclass models:
  - `Listing`
  - `Gift`
  - `FloorStats`
  - `Trait`
- Retry/backoff with `tenacity`, including configurable retryable status codes.
- Per-client concurrency limiting with `asyncio.Semaphore`.
- Request/response hook points for rate-limit telemetry and external throttlers.
- Proxy support through `ClientConfig.proxy` and client constructor `proxy=`.
- Pluggable auth classes: `TonnelAuth`, `PortalsAuth`, `FragmentAuth`, and generic `HeaderAuth`.
- Offline tests with `httpx.MockTransport` fixtures; no paid APIs, credentials, wallets, or network calls required.
- mkdocs skeleton and CI workflow draft.

## Quick start

```bash
python -m pip install -e .
```

```python
import asyncio
from tg_gifts_sdk import PortalsAuth, TonnelAuth, UnifiedClient

async def main() -> None:
    async with UnifiedClient(
        tonnel_auth=TonnelAuth(init_data="telegram-webapp-init-data"),
        portals_auth=PortalsAuth(init_data="telegram-webapp-init-data"),
        proxy="http://user:pass@host:8080",
    ) as client:
        floors = await client.get_floor_stats("Plush Pepe")
        print(floors)

        async for listing in client.stream_listings(gift_name="Plush Pepe", min_price=100):
            print(f"{listing.venue}: {listing.gift_name} @ {listing.price_ton} TON")

asyncio.run(main())
```

## Endpoint verification model

The MVP deliberately separates SDK interface from endpoint discovery:

```python
from tg_gifts_sdk.config import MarketplaceEndpoints
from tg_gifts_sdk.tonnel import TonnelClient

client = TonnelClient(
    endpoints=MarketplaceEndpoints(
        listings="/confirmed/listings/path",
        floor_stats="/confirmed/floor/path",
        gift_detail="/confirmed/gifts/{gift_id}",
    )
)
```

This lets a submitter wire confirmed Tonnel/Portals/Fragment paths after manual browser/API inspection while keeping tests fully offline. Current Tonnel defaults use:

- API base: `https://gifts2.tonnel.network`
- Browser origin/referer: `https://marketplace.tonnel.network/`
- Listings path: `POST /api/pageGifts` with a JSON-stringified Mongo-style `filter` and `user_auth` field.
- Floor stats path: `POST /api/filterStats` with `authData`; without auth the SDK computes a best-effort floor from public listings.

## Development checks

```bash
PYTHONPATH=src pytest -q
python -m compileall -q src tests
ruff check .
python -m pip wheel . --no-deps --no-build-isolation -w dist
```

## Russian summary / Кратко по-русски

`tg-gifts-sdk` — асинхронный Python SDK для Telegram Gifts маркетплейсов Tonnel, Portals и Fragment. Пакет предоставляет единые модели `Listing`, `Gift`, `FloorStats`, `Trait`, retry/backoff, ограничение конкурентности, proxy/auth-конфигурацию и `UnifiedClient` для запросов сразу ко всем площадкам. Tonnel listings теперь проверены read-only через `gifts2.tonnel.network` + `curl_cffi`; Portals/Fragment всё ещё требуют подтверждения перед публикацией/PR.

## Safety notes

- Tests do not hit live marketplaces.
- No secrets are committed or required.
- No wallet operations are performed by this package.
