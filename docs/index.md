# tg-gifts-sdk

Async unified Python SDK for Telegram Gifts marketplaces.

The local MVP provides typed models, async clients, retry/backoff, per-venue concurrency limits, auth/proxy configuration, and a `UnifiedClient` for Tonnel, Portals, and Fragment.

## Current caveat

Endpoint paths are configurable and should be verified manually against public marketplace traffic before a production PR or PyPI release.
