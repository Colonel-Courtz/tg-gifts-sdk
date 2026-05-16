# TON Society bounty #1229 submission

This repository is a submission for [ton-society/grants-and-bounties#1229](https://github.com/ton-society/grants-and-bounties/issues/1229), “Unified Async Python SDK for Telegram Gifts Marketplaces”.

## Implemented scope

- Async clients for Tonnel, Portals, and Fragment.
- Unified `UnifiedClient` aggregator across venues.
- Common typed models: `Listing`, `Gift`, `FloorStats`, and `Trait`.
- Pluggable auth classes for Telegram init data, bearer tokens, API keys, and custom headers.
- Retry/backoff, retryable status handling, concurrency limits, hook points, and proxy support.
- Tonnel public listings adapter using `gifts2.tonnel.network` with browser-origin headers and optional `curl_cffi` TLS impersonation.
- Offline tests using `httpx.MockTransport` fixtures; no secrets or live marketplace credentials required.
- Packaging metadata, `py.typed`, docs skeleton, and GitHub Actions CI workflow.

## Validation

Latest local checks before submission:

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q
.venv/bin/python -m compileall -q src tests
.venv/bin/ruff check .
.venv/bin/mypy src/tg_gifts_sdk
uv build --no-build-isolation
```

Results:

- `pytest`: 5 passed.
- `compileall`: OK.
- `ruff`: all checks passed.
- `mypy strict`: success, no issues in 12 source files.
- Build: source distribution and wheel generated under `dist/`.
- Secret scan: no tokens, private keys, or credential assignments detected in committed source files.

## Notes

- Tests are offline by default and do not hit live marketplaces.
- Marketplace auth/session details are intentionally configurable via auth classes rather than hardcoded.
- PyPI publication can be done from the generated `dist/` artifacts when package ownership/token handling is confirmed.
